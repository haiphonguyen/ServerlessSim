import math
from pyproj import Transformer

class NetworkPhysics:
    """Handles latency, delay, and TCP overhead calculations."""
    def __init__(self, graph):
        self.graph = graph

    def calculate_prop_delay(self, loc1, loc2):
        transformer = Transformer.from_crs("EPSG:3857", "EPSG:4326", always_xy=True)
        lon1, lat1 = transformer.transform(loc1[0], loc1[1])
        lon2, lat2 = transformer.transform(loc2[0], loc2[1])
        R = 6371.0
        lat1_rad = math.radians(lat1)
        lon1_rad = math.radians(lon1)
        lat2_rad = math.radians(lat2)
        lon2_rad = math.radians(lon2)
        dlon = lon2_rad - lon1_rad
        dlat = lat2_rad - lat1_rad
        a = math.sin(dlat/2)**2 + math.cos(lat1_rad) * math.cos(lat2_rad) * math.sin(dlon/2)**2
        c = 2 * math.atan2(math.sqrt(a), math.sqrt(1-a))
        distance_km = R * c
        latency_ms = distance_km * 0.005
        return latency_ms

    def calculate_trans_delay(self, path, packet_size):
        if not path or len(path) < 2 or packet_size is None:
            return 0.001, None 
        
        bottleneck_bandwidth = float('inf')
        bottleneck_level = None

        for i in range(len(path) - 1):
            edge_data = self.graph.get_edge_data(path[i], path[i+1])
            link_capacity = edge_data['bandwidth']
            num_flows = edge_data['num_active_flows'] + 1
            flow_bandwidth = link_capacity / num_flows
            
            if flow_bandwidth < bottleneck_bandwidth:
                bottleneck_bandwidth = flow_bandwidth
                bottleneck_level = edge_data.get('level', 'unknown')

        if bottleneck_bandwidth > 0:
            total_transmission_delay = packet_size / bottleneck_bandwidth
        else:
            total_transmission_delay = float('inf')

        return total_transmission_delay, bottleneck_level

    def calculate_TCP_overhead(self, prop_delay_ms, packet_size):
        rtt = 2 * prop_delay_ms / 1000  
        tcp_connection_overhead = 2 * rtt
        IW_bits = 10 * 1460 * 8  
        num_rtts_slow_start = math.ceil(math.log2(packet_size / IW_bits + 1))
        slow_start_delay = num_rtts_slow_start * rtt
        return tcp_connection_overhead, slow_start_delay