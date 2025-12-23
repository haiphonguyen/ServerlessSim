import Variables
from scheduling.FirstFit import FirstFitScheduler  
from network.LoadBalancer import LoadBalancer  
from core.TrafficGenerator import TrafficGenerator

class System:
    """Orchestrates the simulation, managing servers, requests, and containers."""
    def __init__(self, env, topology, scheduler_class=FirstFitScheduler):
        self.env = env
        self.topology = topology  
        self.clusters = topology.clusters  
        
        self.idle_timeout_cluster = {}
        for app_id in Variables.APPLICATIONS:
            self.idle_timeout_cluster[app_id] = Variables.UNIVERSAL_TIMEOUT
        self.schedulers = {}
        self.app_idle_containers = {}

        for cluster_name, cluster in self.clusters.items():
            self.schedulers[cluster_name] = scheduler_class(env, cluster, self.idle_timeout_cluster)
            self.app_idle_containers[cluster_name] = {}
            for app_id in Variables.APPLICATIONS:
                self.app_idle_containers[cluster_name][app_id] = []
        self.load_balancer = LoadBalancer(env, self, self.schedulers)
        self.traffic_gen = TrafficGenerator(env, self, topology)
        
    def request_generator(self):
        """Delegates request generation to TrafficGenerator."""
        self.traffic_gen.start()

    def handle_request(self, request):
        request.waiting_start_time = self.env.now
        
        link_found, target_clusters = self.topology.find_cluster(request)

        if not link_found:
            self.update_end_statistics(request, 'link_failed')
            return
        
        handle_request_process = self.load_balancer.handle_request(request, target_clusters)
        assignment_result, container, cluster = yield self.env.process(handle_request_process)
        
        if assignment_result:
            self.topology.make_paths(request, target_clusters[cluster])
            yield self.env.process(self.topology.update_request_delay(request, \
                                    target_clusters[cluster], type='upload'))
            self.topology.remove_paths(request, target_clusters[cluster])

            yield self.env.process(container.process_request())

            self.topology.make_paths(request, target_clusters[cluster])
            yield self.env.process(self.topology.update_request_delay(request, \
                                    target_clusters[cluster], type='download'))
            self.topology.remove_paths(request, target_clusters[cluster])

            container.idle_timeout_process = self.env.process(container.idle_lifecycle())
            
            self.update_end_statistics(request, 'success')
        else:
            self.update_end_statistics(request, 'compute_failed')


    def update_start_statistics(self, request):
        Variables.request_stats['generated'] += 1

    def update_end_statistics(self, request, type):
        if type == 'compute_failed':
            Variables.request_stats['blocked_no_server_capacity'] += 1

        else:
            Variables.request_stats['processed'] += 1
            if request.assigned_cluster == Variables.CENTRAL_CLOUD:
                Variables.request_stats['offloaded_to_cloud'] += 1
            total_latency = request.network_delay + request.spawn_time + request.processing_time
            
            Variables.latency_stats['total_latency'] += total_latency
            Variables.latency_stats['spawning_time'] += request.spawn_time
            Variables.latency_stats['processing_time'] += request.processing_time
            Variables.latency_stats['network_time'] += request.network_delay 
            Variables.latency_stats['count'] += 1

            if Variables.SAVE_INDIVIDUAL_LATENCIES:
                Variables.accepted_request_latencies.append((
                    request.origin_node,
                    request.network_delay,
                    request.spawn_time,
                    total_latency,
                    request.bottleneck
                ))
            if request.bottleneck is not None:
                Variables.congested_paths[request.bottleneck] += 1