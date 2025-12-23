import networkx as nx
import json
import random
import Variables
from components.Cluster import Cluster
from network.Provisioning import ClusterProvisioner
from network.Physics import NetworkPhysics
from network.PathFinder import PathFinder

class Topology:
    def __init__(self, env):
        self.network_model = Variables.NETWORK_MODEL
        self.bw_factor_enable = Variables.BW_POPULATION_SCALE_ENABLE
        self.bandwidth_factor = Variables.TRAFFIC_INTENSITY 
        self.link_util_enable = Variables.LINK_UTILIZATION_ENABLE
        self.link_utilization = Variables.LINK_UTILIZATION
        print("Country: ", Variables.COUNTRY_CODE)
        
        self.graph = nx.DiGraph()
        self.env = env
        self.ingress_nodes = []
        self.clusters = {}
        self.cloud_clusters = {}
        self.edge_clusters = {}
        self.node_dc_mapping = {}  
        self.population = 0
        
        # Helper Sub-components
        self.physics = NetworkPhysics(self.graph)
        self.path_finder = PathFinder(self.graph)
        self.provisioner = ClusterProvisioner(self.env, self.graph)
        
        with open(Variables.TOPOLOGY_PATH, 'r') as f:
            edge_data = json.load(f)
        
        for node in edge_data.get('nodes', []):
            node_name = node['name']
            node_id = node_name.replace('_R0', '')  
            node_population = node['population']
            if Variables.POPULATION_SCALE_ENABLE:
                node_population = node_population * (Variables.DEU_POPU / Variables.POPULATION_MAP[Variables.COUNTRY_CODE])
                if node['level'] == 3:
                    self.population += node_population
            self.graph.add_node(node_id, 
                                location=node['location'],
                                level=node['level'],
                                population=node_population,
                                parent=str(node.get('parent', None)),
                                nearby_clusters=None)  
        
        if Variables.POPULATION_SCALE_ENABLE:
            print(f"Total scaled population after scaling: {self.population}")
        
        for link in edge_data.get('links', []):
            n1_name = link['n1']
            n2_name = link['n2']
            n1_id = n1_name.replace('_R0', '')
            n2_id = n2_name.replace('_R0', '')
            
            if n1_id == n2_id:
                continue
            if n1_id in self.graph.nodes and n2_id in self.graph.nodes:
                node1_level = self.graph.nodes[n1_id]['level']
                node2_level = self.graph.nodes[n2_id]['level']
                combined_level = f"{node1_level}-{node2_level}"

                # Use Physics helper
                latency = self.physics.calculate_prop_delay(self.graph.nodes[n1_id]['location'], 
                                                            self.graph.nodes[n2_id]['location'])
                
                if self.bw_factor_enable:
                    bandwidth = float(link.get('bandwidth'))*self.bandwidth_factor 
                else:
                    bandwidth = float(link.get('bandwidth'))
                
                if self.link_util_enable:
                    utilization = self.link_utilization[combined_level]
                    bandwidth = bandwidth * (1 - utilization)
                
                self.graph.add_edge(n1_id, n2_id, 
                                       bandwidth=bandwidth, 
                                       num_active_flows=0, 
                                       latency=latency,
                                       level=combined_level)

        for cluster in edge_data['clusters']:
            cluster_name = cluster['name']
            self.clusters[cluster_name] = Cluster(self.env, cluster)
            if "cloud" in cluster_name:
                self.cloud_clusters[cluster_name] = self.clusters[cluster_name]
            elif "edge" in cluster_name:
                self.edge_clusters[cluster_name] = self.clusters[cluster_name]
        
        if "edge" in Variables.CLUSTER_STRATEGY:
            # Use Provisioner helper
            self.edge_clusters, mapping = self.provisioner.defined_edge_DCs(
                Variables.EDGE_DC_LEVEL, Variables.CLUSTER_STRATEGY, 
                Variables.EDGE_SERVER_PROVISION_STRATEGY, Variables.NUM_DC_PER_RING
            )
            self.node_dc_mapping = mapping
            self.clusters.update(self.edge_clusters)
            
            for node_id in [n for n, data in self.graph.nodes(data=True) if data.get('level') == 3]:
                nearby_clusters = self.get_nearby(Variables.CLUSTER_STRATEGY, node_id, Variables.EDGE_DC_LEVEL)
                self.graph.nodes[node_id]['nearby_clusters'] = nearby_clusters

        self.define_ingress_nodes(mode=Variables.INGRESS_MODE)
    
    def define_ingress_nodes(self, mode = 'country'):
        if mode == 'country':
            self.ingress_nodes = [node for node, data in self.graph.nodes(data=True) if data.get('level') == 3]
        elif mode == 'cities':
            node_1_list = list(Variables.EXAMINED_CITIES.values())
            for node, data in self.graph.nodes(data=True):
                if data.get('level') == 3:
                    grandparent = self.graph.nodes[data.get('parent')].get('parent')
                    if grandparent in node_1_list:
                        self.ingress_nodes.append(node)

    def get_link_utilization(self):
        utilization_stats = {}
        level_edges = {}
        for n1, n2, data in self.graph.edges(data=True):
            bandwidth = data.get('bandwidth', 0)
            available_bw = data.get('available_bandwidth', 0)
            level = data.get('level', 'unknown')
            utilization = ((bandwidth - available_bw) / bandwidth) * 100 
            if level not in level_edges:
                level_edges[level] = { 'count': 0, 'total_utilization': 0 }
            level_edges[level]['count'] += 1
            level_edges[level]['total_utilization'] += utilization
        
        for level, stats in level_edges.items():
            if stats['count'] > 0:
                utilization_stats[level] = stats['total_utilization'] / stats['count']
        return utilization_stats
    
    # Delegated methods
    def find_possible_path(self, src, dst):
        return self.path_finder.find_possible_path(src, dst)
    
    def find_hierachical_path(self, src, dst):
        return self.path_finder.find_hierachical_path(src, dst)
        
    def get_cached_path(self, src, dst):
        return self.path_finder.get_cached_path(src, dst)
        
    def save_cached_path(self, src, dst, path):
        self.path_finder.save_cached_path(src, dst, path)
        
    def get_path_prop_delay(self, path):
        return self.path_finder.get_path_prop_delay(path)

    def update_request_delay(self, request, paths, type='upload'):
        if type == 'upload':
            path_direct, path_indirect = paths[0], paths[1]
            packet_size_direct = request.packet_size_direct_upload
            packet_size_indirect = request.packet_size_indirect_upload
        elif type == 'download':
            path_direct, path_indirect = paths[0][::-1], paths[1][::-1]
            packet_size_direct = request.packet_size_direct_download
            packet_size_indirect = request.packet_size_indirect_download
        else:
            raise ValueError(f"Unknown delay type: {type}")
        
        prop_delay = self.get_path_prop_delay(path_direct)
        tcp_connection_overhead, slow_start_delay = self.physics.calculate_TCP_overhead(prop_delay, packet_size_direct)
        trans_delay_direct, bottleneck_direct = self.physics.calculate_trans_delay(path_direct, packet_size_direct)
        trans_delay_indirect, bottleneck_indirect = 0, None

        if request.data_path_required:
            prop_delay += self.get_path_prop_delay(path_indirect)
            trans_delay_indirect, bottleneck_indirect = self.physics.calculate_trans_delay(path_indirect, packet_size_indirect)

        request.prop_delay += (prop_delay / 1000) 
        
        max_trans_delay = max(trans_delay_direct, trans_delay_indirect)
        if max_trans_delay > request.max_trans_delay:
            request.max_trans_delay = max_trans_delay
            if max_trans_delay ==  trans_delay_direct:
                request.bottleneck = bottleneck_direct
            else:
                request.bottleneck = bottleneck_indirect

        trans_delay = prop_delay / 1000 + tcp_connection_overhead + slow_start_delay \
                    + trans_delay_direct + trans_delay_indirect
        yield self.env.timeout(trans_delay)
        request.network_delay += trans_delay

    def make_paths(self, request, paths):
        if paths[0] and len(paths[0]) >= 2:
            for i in range(len(paths[0])-1):
                self.graph[paths[0][i]][paths[0][i+1]]['num_active_flows'] += 1
        if request.data_path_required and paths[1] and len(paths[1]) >= 2:
            for i in range(len(paths[1])-1):
                self.graph[paths[1][i]][paths[1][i+1]]['num_active_flows'] += 1

    def remove_paths(self, request, paths):
        if paths[0] and len(paths[0]) >= 2:
            for i in range(len(paths[0])-1):
                self.graph[paths[0][i]][paths[0][i+1]]['num_active_flows'] -= 1
        if request.data_path_required and paths[1] and len(paths[1]) >= 2:
            for i in range(len(paths[1])-1):
                self.graph[paths[1][i]][paths[1][i+1]]['num_active_flows'] -= 1

    def find_cluster(self, request):
        list_paths = {}
        found_direct = False
        found_indirect = False

        if Variables.CLUSTER_STRATEGY == 'centralized_cloud':
            found_direct, path_direct = self.find_possible_path(request.origin_node,
                self.clusters[Variables.CENTRAL_CLOUD].node)
            if found_direct:
                if request.data_path_required:
                    found_indirect, path_indirect = self.find_possible_path(
                        self.clusters[Variables.CENTRAL_CLOUD].node,
                        request.data_node)
                else:
                    found_indirect = True
                    path_indirect = []
            if found_direct and found_indirect:
                list_paths[self.clusters[Variables.CENTRAL_CLOUD]] = [path_direct, path_indirect]
                return True, list_paths
            else:
                return False, {}
        else:
            nearby_clusters = self.graph.nodes[request.origin_node]['nearby_clusters']
            for cluster in nearby_clusters:
                found_direct, path_direct = self.find_possible_path(
                    request.origin_node,
                    cluster.node
                )
                if found_direct:
                    if request.data_path_required:
                        found_indirect, path_indirect = self.find_possible_path(
                            cluster.node,
                            request.data_node
                        )
                    else:
                        found_indirect = True
                        path_indirect = []
                if found_direct and found_indirect:
                    list_paths[cluster] = [path_direct, path_indirect]
            if not list_paths:
                return False, {}
            else:
                return True, list_paths
    
    def get_nearby(self, type, node, level=None):
        sorted_clusters = []
        if type.startswith('massive'):
            if level == 1:
                parent = self.graph.nodes[self.graph.nodes[node]['parent']]['parent']
            elif level == 2:
                parent = self.graph.nodes[node]['parent']
            elif level == 3:
                parent = node
            for cluster_name, cluster in self.edge_clusters.items():
                if cluster.node == parent:
                    sorted_clusters.append(cluster) 
                    break
        elif type.startswith('x_per_ring'):
            nearby_dc_nodes = self.node_dc_mapping.get(node, [])
            if len(nearby_dc_nodes) == 1:
                dc_node = nearby_dc_nodes[0]
                for cluster_name, cluster in self.edge_clusters.items():
                    if cluster.node == dc_node:
                        sorted_clusters.append(cluster)
                        break
            elif len(nearby_dc_nodes) > 1:
                min_hops = float('inf')
                nearest_clusters = []
                for dc_node in nearby_dc_nodes:
                    path = self.get_cached_path(node, dc_node)
                    if not path:
                        path = self.find_hierachical_path(node, dc_node)
                        if path:
                            self.save_cached_path(node, dc_node, path)
                    if path:
                        hops = len(path) - 1
                        if hops < min_hops:
                            min_hops = hops
                            nearest_clusters = [dc_node]
                        elif hops == min_hops:
                            nearest_clusters.append(dc_node)
                if nearest_clusters:
                    selected_dc = random.choice(nearest_clusters)
                    for cluster_name, cluster in self.edge_clusters.items():
                        if cluster.node == selected_dc:
                            sorted_clusters.append(cluster)
                            break
        
        if 'cloud' in type:
            for cluster_name, cluster in self.cloud_clusters.items():
                if cluster_name == Variables.CENTRAL_CLOUD:
                    sorted_clusters.append(cluster) 
                    break  
        return sorted_clusters