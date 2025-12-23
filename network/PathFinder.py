import networkx as nx

class PathFinder:
    """Handles routing, path discovery, and caching."""
    def __init__(self, graph):
        self.graph = graph
        self.path_cache = {}
        self.path_latency_cache = {}

    def get_cached_path(self, src, dst):
        cache_key = (src, dst)
        return self.path_cache.get(cache_key, None)

    def save_cached_path(self, src, dst, path):
        cache_key = (src, dst)
        self.path_cache[cache_key] = path

    def get_path_prop_delay(self, path):
        if not path or len(path) < 2:
            return 0
        if path[0] <= path[-1]:
            path_key = tuple(path)
        else:
            path_key = tuple(reversed(path))
        
        if path_key in self.path_latency_cache:
            return self.path_latency_cache[path_key]
        
        total_latency = sum(self.graph.get_edge_data(path[i], path[i+1])['latency'] 
                           for i in range(len(path)-1))
        self.path_latency_cache[path_key] = total_latency
        return total_latency

    def find_possible_path(self, src, dst):
        path = self.get_cached_path(src, dst)
        if not path:
            path = self.find_hierachical_path(src, dst)
        if path:
            self.save_cached_path(src, dst, path)
            return True, path
        else:
            return False, None

    def find_hierachical_path(self, src, dst):
        src_level = self.graph.nodes[src]['level']
        dst_level = self.graph.nodes[dst]['level']
        
        if src_level != dst_level:
            higher_level = max(src_level, dst_level)
            lower_level = min(src_level, dst_level)
            node_a = src if self.graph.nodes[src]['level'] == higher_level else dst
            node_b = dst if node_a == src else src
            node_a_parent = self.graph.nodes[src]['parent']
            path = [node_a]
            
            while self.graph.nodes[node_a]['level'] > lower_level:
                if self.graph.nodes[node_a]['level'] == 1:
                    path += [node_a_parent]
                    if node_a_parent != node_b:
                        path += [node_b]
                    return path
                cached_path = self.get_cached_path(node_a, node_a_parent)
                if cached_path:
                    path += cached_path[1:]  
                else:
                    try:
                        cached_path = nx.shortest_path(self.graph, node_a, node_a_parent, weight=None)
                        path += cached_path[1:]
                        self.save_cached_path(node_a, node_a_parent, cached_path)
                    except nx.NetworkXNoPath:
                        return None
                node_a = node_a_parent
                node_a_parent = self.graph.nodes[node_a].get('parent', None)
            return path
                
        elif src_level == dst_level and src_level == 0:
            if src == dst:
                return [src]
            else:
                return [src, dst]
        else:
            src_parent = self.graph.nodes[src]['parent']
            dst_parent = self.graph.nodes[dst]['parent']
            if src_parent == dst_parent:
                return nx.shortest_path(self.graph, src, dst, weight='latency')
            else:
                path_1 = nx.shortest_path(self.graph, src, src_parent, weight='latency')
                path_2 = nx.shortest_path(self.graph, dst_parent, dst, weight='latency')
                src_grandparent = self.graph.nodes[src_parent]['parent']
                dst_grandparent = self.graph.nodes[dst_parent]['parent']
                if src_grandparent == dst_grandparent:
                    path_3 = nx.shortest_path(self.graph, src_parent, dst_parent, weight='latency')
                    path_final = path_1 + path_3[1:] + path_2[1:]
                    return path_final
                else:
                    path_4 = nx.shortest_path(self.graph, src_parent, src_grandparent, weight='latency')
                    path_5 = nx.shortest_path(self.graph, dst_grandparent, dst_parent, weight='latency')
                    src_ggparent = self.graph.nodes[src_grandparent]['parent']
                    dst_ggparent = self.graph.nodes[dst_grandparent]['parent']
                    if self.graph.has_edge(src_grandparent, src_ggparent) and \
                        self.graph.has_edge(dst_grandparent, dst_ggparent):
                        if src_ggparent == dst_ggparent:
                            path_final = path_1 + path_4[1:] + [src_ggparent] + path_5 + path_2[1:]
                            return path_final
                        else:
                            if self.graph.has_edge(src_ggparent, dst_ggparent):
                                path_final = path_1 + path_4[1:] + [src_ggparent, dst_ggparent] + path_5 + path_2[1:]
                                return path_final
                            else:
                                print(f"Error in finding path: greate grandparents")
                                exit(1)
                    else:
                        print(f"Error in finding path")
                        exit(1)