import simpy
import random
import time

from core.System import System
from Variables import *
from network.Topology import Topology
from scheduling.FirstFit import FirstFitScheduler  
from scheduling.BestFit import BestFitScheduler

def track_progress(env, total_time):
    last_percentage = -1  
    start_time = time.time()
    last_real_time = start_time
    
    while True:
        current_percentage = int((env.now / total_time) * 10) * 10  
        
        if current_percentage > last_percentage and current_percentage <= 100:
            current_real_time = time.time()
            elapsed_since_last = current_real_time - last_real_time
            elapsed_total = current_real_time - start_time
            print(f"Progress: {current_percentage}% complete - It takes {elapsed_since_last:.2f}s, {elapsed_total:.2f}s total")
            last_percentage = current_percentage
            last_real_time = current_real_time
            
        if env.now >= total_time:
            if last_percentage < 100:
                current_real_time = time.time()
                elapsed_since_last = current_real_time - last_real_time
                elapsed_total = current_real_time - start_time
                print(f"Simulation progress: 100% complete - Real time: {elapsed_since_last:.2f}s for this 10%, {elapsed_total:.2f}s total")
            break
            
        yield env.timeout(total_time*2 / 100)  

print("--- Simulation Start ---")
print(f"Simulation time is: {SIM_TIME} time units.")

random.seed(RANDOM_SEED)
env = simpy.Environment()

topology = Topology(env)

scheduler_class = FirstFitScheduler
# scheduler_class = BestFitScheduler  

system = System(env, topology, scheduler_class=scheduler_class)

system.request_generator()

env.process(track_progress(env, SIM_TIME))

env.run(until=SIM_TIME)

print("-" * 20)
print(f"--- Simulation End at time {env.now:.2f} ---")
print("\n--- Overall Simulation Statistics ---")

for key, value in request_stats.items():
    print(f"{key.replace('_', ' ').capitalize()}: {value}")

results = log_ave_result()

print(f"{'Total requests counted':<30}: {latency_stats['count']}")
if request_stats['generated'] > 0:
    print(f"{'Blocking percentage':<30}: {results['blocking_percentage']:.2f}%")
    if results['blocking_percentage'] > 0:
        print(f"  {' - Due to computing':<28}: {request_stats['blocked_no_server_capacity'] / request_stats['generated'] * 100:.2f}%")
        print(f"  {' - Due to link':<28}: {request_stats['blocked_no_path'] / request_stats['generated'] * 100:.2f}%")

print(f"{'Average Offloaded to Cloud':<30}: {results['avg_offloaded_to_cloud']:.2f}%")

if latency_stats['count'] > 0:
    print("\n--- Average Latencies in Second---")
    print(f"{'Average Total Latency':<30}: {results['avg_total_latency']:.3f}")
    print(f"{'Average Propagation Delay':<30}: {latency_stats['propagation_delay'] / latency_stats['count']:.3f}")
    print(f"{'Average Spawn Time':<30}: {results['avg_spawn_time']:.3f}")
    print(f"{'Average Processing Time':<30}: {results['avg_processing_time']:.3f}")
    print(f"{'Average Network Time':<30}: {results['avg_network_time']:.3f}")

print("\n--- Cluster Statistics ---")
total_clusters = len(topology.edge_clusters)
if total_clusters > 0:
    total_cpu_usage = 0
    total_ram_usage = 0
    total_cpu_reserve = 0
    total_ram_reserve = 0
    total_power_cluster = 0
    total_power_server = 0
    total_energy = 0
    
    for cluster_name, cluster in topology.edge_clusters.items():
        total_cpu_usage += cluster.get_mean_cpu('cluster', 'usage')
        total_ram_usage += cluster.get_mean_ram('cluster', 'usage')
        total_cpu_reserve += cluster.get_mean_cpu('cluster', 'reserve')
        total_ram_reserve += cluster.get_mean_ram('cluster', 'reserve')
        total_power_cluster += cluster.get_mean_power('cluster')
        total_power_server += cluster.get_mean_power('server')
        total_energy += cluster.total_energy_usage_area
    
    avg_cpu_usage = total_cpu_usage / total_clusters
    avg_ram_usage = total_ram_usage / total_clusters
    avg_cpu_reserve = total_cpu_reserve / total_clusters
    avg_ram_reserve = total_ram_reserve / total_clusters
    avg_power_cluster = total_power_cluster / total_clusters
    avg_power_server = total_power_server / total_clusters
    
    print(f"--- Average Metrics Across All Clusters ({total_clusters} clusters) ---")
    print(f"  {'Avg CPU Usage (%)':<28}: {avg_cpu_usage:.2f}%")
    print(f"  {'Avg RAM Usage (%)':<28}: {avg_ram_usage:.2f}%")
    print(f"  {'Avg CPU Reserve (%)':<28}: {avg_cpu_reserve:.2f}%")
    print(f"  {'Avg RAM Reserve (%)':<28}: {avg_ram_reserve:.2f}%")
    print(f"  {'Avg Power Usage (Cluster)':<28}: {avg_power_cluster:.2f} Watts")
    print(f"  {'Total Energy Consumption':<28}: {total_energy:.2f} Joules")

else:
    print("No edge clusters available to calculate averages")

print("\n--- Topology Link Utilizations ---")
if NETWORK_MODEL == "reservation":
    print("Warning: These are instantaneous values at the end of the simulation, not time-averaged.")
    link_utilization = topology.get_link_utilization()
    print("Link Utilizations (%):")
    for link, value in link_utilization.items():
        percentage = value * 100  
        print(f"  Link {link:<6}: {percentage:.2f}%")
else:
    print("Congestion path statistics:")
    for path, count in results['congested_paths'].items():
        print(f" Congested by path {path}: {count}")