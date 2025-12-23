class Request:
    """Represents a request arriving at the system."""
    def __init__(self, req_id, arrival_time, resource_demand, origin_node=None, data_node=None, app_id=None):
        self.id = req_id
        self.arrival_time = arrival_time
        self.cpu_warm = resource_demand["cpu_warm"]
        self.ram_warm = resource_demand["ram_warm"]
        self.cpu_demand = resource_demand["cpu_demand"]
        self.ram_demand = resource_demand["ram_demand"]
        self.packet_size_direct_upload = resource_demand["packet_size_direct_upload"] 
        self.packet_size_direct_download = resource_demand["packet_size_direct_download"] 
        self.packet_size_indirect_upload = resource_demand["packet_size_indirect_upload"] 
        self.packet_size_indirect_download = resource_demand["packet_size_indirect_download"] 
        self.data_path_required = resource_demand["data_path_required"] 
        self.data_node = data_node
        self.start_service_time = -1 
        self.end_service_time = -1   
        self.origin_node = origin_node 
        self.local_edge_cluster = None 
        self.spawn_time = 0.0
        self.prop_delay = 0.0
        self.network_delay = 0.0
        self.processing_time = 0.0 
        self.potential_prop_delays = {}
        self.app_id = app_id 
        self.assigned_cluster = None 
        self.waiting_time = 0.0 
        self.waiting_start_time = -1 
        self.state = "Pending" 
        self.max_trans_delay = -1
        self.bottleneck = None 

    def __str__(self):
        app_info = f" [App: {self.app_id}]" if self.app_id else ""
        cluster_info = f" [Cluster: {self.assigned_cluster}]" if self.assigned_cluster else ""
        return f"Req_{self.id} from {self.origin_node}{app_info}{cluster_info}"