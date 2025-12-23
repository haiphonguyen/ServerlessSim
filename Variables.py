import random

# constants
DEU_POPU = 83
AUS_POPU = 27
VNM_POPU = 100

POPULATION_MAP = {
    "DEU": DEU_POPU,
    "AUS": AUS_POPU,
    "VNM": VNM_POPU
}

# --- Configuration ---
RANDOM_SEED = 42
SIM_TIME = 400 
METRIC_RECORDED_TIME = 0 
VERBOSE = False 

# Container Parameters
CONTAINER_ASSIGN_RATE = 1000000.0 

# Topology configuration
USE_TOPOLOGY = True 
COUNTRY_CODE = "VNM"  
TOPOLOGY_PATH = f"./topology/countries/{COUNTRY_CODE}/result.json"
NETWORK_MODEL = "ps" 

CLUSTER_STRATEGY = "massive_edge" 
CENTRAL_CLOUD = "central_cloud"  
EDGE_SERVER_NUMBER = 15000  
EDGE_DC_LEVEL = 1
NUM_DC_PER_RING = 2  
EDGE_SERVER_PROVISION_STRATEGY = "population_weighted"  
CLOUD_SPAWN_TIME_FACTOR = 0.5  
CLOUD_PROCESSING_TIME_FACTOR = 0.6  
INGRESS_MODE = 'country' 
EXAMINED_CITIES = {
    'Frankfurt': '12860',
}

# Define utilization for connected links
BW_POPULATION_SCALE_ENABLE = False
LINK_UTILIZATION_ENABLE = True 
POPULATION_SCALE_ENABLE = True 

LINK_UTILIZATION = {
    '3-3': 0.5, '3-2': 0.5, '2-3': 0.5, '2-2': 0.5, '2-1': 0.5,
    '1-2': 0.5, '1-1': 0.5, '1-0': 0.5, '0-1': 0.5, '0-0': 0.5,
} 

# --- Multi-Cluster Configuration ---
TRAFFIC_INTENSITY = 0.001  
NODE_INTENSITY = 10  

APPLICATIONS = {
    "app1": { 
        "service_rate": 1/5.0,  
        "base_spawn_time": 5.0,  
        "min_warm_cpu": 0.5,  
        "max_warm_cpu": 0.5,  
        "min_warm_ram": 5.0,  
        "max_warm_ram": 5.0, 
        "min_req_cpu": 20.0,  
        "max_req_cpu": 20.0,  
        "min_req_ram": 7.0,  
        "max_req_ram": 7.0,  
        "data_location": "12876",  
        "packet_size_direct_upload": 163886080,  
        "packet_size_direct_download": 81920,  
        "data_path_required": False,  
        "packet_size_indirect_upload": 0,  
        "packet_size_indirect_download": 0,  
    },
}

UNIVERSAL_TIMEOUT = 2  

# Statistics
request_stats = {
    'generated': 0, 'processed': 0,
    'blocked_no_server_capacity': 0, 
    'blocked_spawn_failed': 0,      
    'blocked_no_path': 0,  
    'offloaded_to_cloud': 0,  
    'container_spawns_initiated': 0,
    'container_spawns_failed': 0,
    'container_spawns_succeeded': 0,
    'containers_reused': 0,
    'containers_removed_idle': 0,
    'reuse_oom_failures': 0 
}

congested_paths = {
    '3-3': 0, '3-2': 0, '2-2': 0, '2-1': 0, '1-1': 0, '1-0': 0, '0-0': 0,
}

accumulated_path_latency = {
    '3-3': 0, '3-2': 0, '2-2': 0, '2-1': 0, '1-1': 0, '1-0': 0, '0-0': 0,
}

SAVE_INDIVIDUAL_LATENCIES = False  
accepted_request_latencies = []  

# App-specific statistics
app_stats = {}
for app_id in APPLICATIONS:
    app_stats[app_id] = {
        'generated': 0, 'processed': 0,
        'blocked_no_server_capacity': 0,
        'blocked_spawn_failed': 0,
        'blocked_no_path': 0,
        'container_spawns_initiated': 0,
        'container_spawns_failed': 0,
        'container_spawns_succeeded': 0,
        'containers_reused': 0,
        'containers_removed_idle': 0,
        'reuse_oom_failures': 0,
        'bocked_no_path_level_3-3': 0, 'bocked_no_path_level_3-2': 0,
        'bocked_no_path_level_2-2': 0, 'bocked_no_path_level_2-1': 0,
        'bocked_no_path_level_1-1': 0, 'bocked_no_path_level_1-0': 0,
        'bocked_no_path_level_0-0': 0,
    }

latency_stats = {
    'total_latency': 0.0,
    'propagation_delay': 0.0,
    'spawning_time': 0.0,
    'processing_time': 0.0,
    'waiting_time': 0.0,  
    'network_time': 0.0,  
    'count': 0
}

app_latency_stats = {}
for app_id in APPLICATIONS:
    app_latency_stats[app_id] = {
        'total_latency': 0.0,
        'propagation_delay': 0.0,
        'spawning_time': 0.0,
        'processing_time': 0.0,
        'waiting_time': 0.0,  
        'count': 0
    }

def generate_app_demands(app_id):
    app_config = APPLICATIONS[app_id]
    generated_resource = {
        "cpu_warm": app_config["min_warm_cpu"],
        "ram_warm": app_config["min_warm_ram"],
        "cpu_demand": app_config["min_req_cpu"],
        "ram_demand": app_config["min_req_ram"],
        "packet_size_direct_upload": app_config["packet_size_direct_upload"],
        "packet_size_direct_download": app_config["packet_size_direct_download"],
        "packet_size_indirect_upload": app_config["packet_size_indirect_upload"],
        "packet_size_indirect_download": app_config["packet_size_indirect_download"],
        "data_path_required": app_config["data_path_required"],
    }
    return generated_resource

def log_ave_result():
    total_blocked = request_stats['blocked_no_server_capacity'] + request_stats['blocked_spawn_failed'] \
                    + request_stats['blocked_no_path']
    block_perc = (total_blocked / request_stats['generated'] * 100) if request_stats['generated'] > 0 else 0
    accepted_req = request_stats['generated'] - total_blocked
    avg_offloaded = (request_stats['offloaded_to_cloud'] * 100 / request_stats['processed']) if request_stats['processed'] > 0 else 0
    
    if latency_stats['count'] > 0:
        avg_total = latency_stats['total_latency'] / latency_stats['count']
        avg_spawn = latency_stats['spawning_time'] / latency_stats['count']
        avg_proc = latency_stats['processing_time'] / latency_stats['count']
        avg_wait = latency_stats['network_time'] / latency_stats['count']
    else:
        avg_total, avg_spawn, avg_proc, avg_wait = 0, 0, 0, 0
    
    congested_paths_dict = congested_paths.copy()
    
    results = {
        'blocking_percentage': float(f"{block_perc:.2f}"),
        'accepted_requests': accepted_req,
        'avg_offloaded_to_cloud': float(f"{avg_offloaded:.2f}"),
        'avg_total_latency': float(f"{avg_total:.3f}"),
        'avg_spawn_time': float(f"{avg_spawn:.3f}"),
        'avg_processing_time': float(f"{avg_proc:.3f}"),
        'avg_network_time': float(f"{avg_wait:.3f}"),
        'congested_paths': congested_paths_dict
    }
    return results