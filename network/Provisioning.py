import Variables
from components.Cluster import Cluster
import random

class ClusterProvisioner:
    """Handles logic for creating and placing edge clusters."""
    def __init__(self, env, graph):
        self.env = env
        self.graph = graph

    def equally(self, level):
        level_nodes = [node for node, data in self.graph.nodes(data=True) if data.get('level') == level]
        num_level_nodes = len(level_nodes)
        servers_per_cluster = Variables.EDGE_SERVER_NUMBER // num_level_nodes
        remaining_servers = Variables.EDGE_SERVER_NUMBER % num_level_nodes
        
        edge_clusters = {}
        for i, node_name in enumerate(level_nodes):
            num_servers = servers_per_cluster + (1 if i < remaining_servers else 0)
            cluster_name = f"edge-{node_name}"
            config = {
                "name": cluster_name, "node": node_name, "num_servers": num_servers,
                "server_cpu": 100.0, "server_ram": 100.0, "power_max": 60, "power_min": 10
            }
            edge_clusters[cluster_name] = Cluster(self.env, config)
        return edge_clusters

    def population_massive(self, level):
        level_nodes_data = {node: data['population'] for node, data in self.graph.nodes(data=True) if data.get('level') == level}
        total_population = sum(level_nodes_data.values())
        server_distribution = {node: (pop / total_population) * Variables.EDGE_SERVER_NUMBER for node, pop in level_nodes_data.items()}
        
        allocated_servers = {node: int(dist) for node, dist in server_distribution.items()}
        remainders = {node: dist - int(dist) for node, dist in server_distribution.items()}
        
        num_allocated = sum(allocated_servers.values())
        servers_to_distribute = Variables.EDGE_SERVER_NUMBER - num_allocated
        sorted_nodes_by_remainder = sorted(remainders, key=remainders.get, reverse=True)
        
        for i in range(servers_to_distribute):
            node_to_get_server = sorted_nodes_by_remainder[i]
            allocated_servers[node_to_get_server] += 1
            
        edge_clusters = {}
        for node_name, num_servers in allocated_servers.items():
            if num_servers > 0:
                cluster_name = f"edge-{node_name}"
                config = {
                    "name": cluster_name, "node": node_name, "num_servers": num_servers,
                    "server_cpu": 100.0, "server_ram": 100.0, "power_max": 60, "power_min": 10
                }
                edge_clusters[cluster_name] = Cluster(self.env, config)
        return edge_clusters

    def pop_x_per_ring(self, level, number):
        if level not in [2, 3]:
            raise ValueError(f"pop_x_per_ring strategy only supports level 2 or 3, got {level}")
        
        parent_groups = {}
        group_populations = {}
        
        for node, data in self.graph.nodes(data=True):
            if data.get('level') == level:
                parent = data.get('parent')
                if parent not in parent_groups:
                    parent_groups[parent] = []
                    group_populations[parent] = 0
                parent_groups[parent].append((node, data['population']))
                group_populations[parent] += data['population']
        
        selected_nodes_by_ring = {}  
        for parent, nodes_list in parent_groups.items():
            sorted_nodes = sorted(nodes_list, key=lambda x: x[1], reverse=True)
            top_nodes = sorted_nodes[:min(number, len(sorted_nodes))]
            selected_nodes_by_ring[parent] = [(node, group_populations[parent]) for node, _ in top_nodes]
        
        total_population = sum(group_populations.values())
        ring_server_allocation = {}
        ring_server_remainders = {}
        
        for parent, group_pop in group_populations.items():
            allocation = (group_pop / total_population) * Variables.EDGE_SERVER_NUMBER
            ring_server_allocation[parent] = int(allocation)
            ring_server_remainders[parent] = allocation - int(allocation)
        
        num_allocated = sum(ring_server_allocation.values())
        servers_to_distribute = Variables.EDGE_SERVER_NUMBER - num_allocated
        sorted_rings_by_remainder = sorted(ring_server_remainders, key=ring_server_remainders.get, reverse=True)
        
        for i in range(servers_to_distribute):
            ring_to_get_server = sorted_rings_by_remainder[i]
            ring_server_allocation[ring_to_get_server] += 1
        
        edge_clusters = {}
        for parent, nodes_list in selected_nodes_by_ring.items():
            total_servers_for_ring = ring_server_allocation[parent]
            num_nodes_in_ring = len(nodes_list)
            servers_per_node = total_servers_for_ring // num_nodes_in_ring
            remaining_servers = total_servers_for_ring % num_nodes_in_ring
            
            for i, (node_name, _) in enumerate(nodes_list):
                num_servers = servers_per_node + (1 if i < remaining_servers else 0)
                if num_servers > 0:
                    cluster_name = f"edge-{node_name}"
                    config = {
                        "name": cluster_name, "node": node_name, "num_servers": num_servers,
                        "server_cpu": 100.0, "server_ram": 100.0, "power_max": 60, "power_min": 10
                    }
                    edge_clusters[cluster_name] = Cluster(self.env, config)
        
        node_dc_mapping = {}
        if level == 3:
            for parent, dc_nodes_list in selected_nodes_by_ring.items():
                dc_node_ids = [dc_node for dc_node, _ in dc_nodes_list]
                all_level3_in_group = [node for node, _ in parent_groups[parent]]
                for node_id in all_level3_in_group:
                    node_dc_mapping[node_id] = dc_node_ids
        
        elif level == 2:
            dc_node_ids = [dc_node for nodes_list in selected_nodes_by_ring.values() 
                          for dc_node, _ in nodes_list]
            for grandparent in selected_nodes_by_ring.keys():
                all_level2_in_group = [node for node, _ in parent_groups[grandparent]]
                group_dc_nodes = [dc for dc in dc_node_ids if dc in all_level2_in_group]
                for node, data in self.graph.nodes(data=True):
                    if data.get('level') == 3 and data.get('parent') in all_level2_in_group:
                        node_dc_mapping[node] = group_dc_nodes
        
        return edge_clusters, node_dc_mapping

    def defined_edge_DCs(self, level, cluster_strategy, strategy='equally', number=1):
        node_dc_mapping = {}
        if strategy == 'equally':
            if "massive" in cluster_strategy:
                edge_clusters = self.equally(level)
            else:
                raise ValueError(f"Unknown edge DC provisioning cluster strategy for 'equally': {cluster_strategy}")
        elif strategy == 'population_weighted':
            if "massive" in cluster_strategy:
                edge_clusters = self.population_massive(level)
            elif 'x_per_ring' in cluster_strategy:
                edge_clusters, node_dc_mapping = self.pop_x_per_ring(level, number)
            else:
                raise ValueError(f"Unknown edge DC provisioning cluster strategy for 'population_weighted': {cluster_strategy}")
        else:
            raise ValueError(f"Unknown edge DC provisioning strategy: {strategy}")

        if not edge_clusters:
            print(f"Warning: No level {level} nodes found to create edge clusters.")
            return {}, {}

        print(f"Defined {len(edge_clusters)} edge clusters at node level {level} with '{strategy}' strategy.")
        return edge_clusters, node_dc_mapping