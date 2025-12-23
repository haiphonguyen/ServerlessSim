import random
import Variables

class LoadBalancer:
    def __init__(self, env, system, schedulers, 
                 cluster_selection_strategy="edge_first",
                 container_selection_strategy="random",
                 request_handling_strategy="greedy"):
        self.env = env
        self.system = system
        self.schedulers = schedulers 
        self.cluster_selection_strategy = cluster_selection_strategy
        self.container_selection_strategy = container_selection_strategy
        self.request_handling_strategy = request_handling_strategy
        
    def select_cluster(self, request, viable_clusters, paths=None):
        if self.cluster_selection_strategy == "edge_first":
            return self._edge_first_selection(request, viable_clusters, paths)
        else:
            raise ValueError(f"Unknown cluster selection strategy: {self.cluster_selection_strategy}")
            
    def _edge_first_selection(self, request, viable_clusters, paths=None):
        if 'edge' in viable_clusters:
            return 'edge'
        elif 'cloud' in viable_clusters:
            return 'cloud'
        else:
            return random.choice(viable_clusters)
    
    def get_container_for_request(self, idle_container_pool):
        if self.container_selection_strategy == "random":
            return self._get_random_container(idle_container_pool)
        else:
            raise ValueError(f"Unknown container selection strategy: {self.container_selection_strategy}")
    
    def _get_random_container(self, idle_container_pool):
        if len(idle_container_pool.items) > 0:
            containers = list(idle_container_pool.items)
            return random.choice(containers)
        return None
        
    def handle_request(self, request, viable_clusters):
        if self.request_handling_strategy == "greedy":
            return self._handle_request_greedy(request, viable_clusters)
        else:
            raise ValueError(f"Unknown request handling strategy: {self.request_handling_strategy}")
            
    def _handle_request_greedy(self, request, viable_clusters):
        for cluster in viable_clusters:
            cluster_name = cluster.name
            idle_container_pool = self.system.app_idle_containers[cluster_name][request.app_id]
            if len(idle_container_pool) > 0:
                container = self.assign_request_to_container(cluster_name, idle_container_pool, request, False)
                if container:
                    return True, container, cluster
            
            scheduler = self.schedulers[cluster_name]
            spawn_result, container = yield self.env.process(scheduler.spawn_container_for_request(request, self.system))            
            
            if spawn_result:
                return True, container, cluster
            else:
                if Variables.VERBOSE:
                    print(f"{self.env.now:.2f} - No server with sufficient capacity in {cluster_name} cluster for {request}")
        
        if Variables.VERBOSE:
            print(f"{self.env.now:.2f} - BLOCK: No cluster with sufficient capacity for {request}")
        return False, None, None
                
    def assign_request_to_container(self, cluster_name, idle_container_pool, request, is_new_spawn=False):
        container = idle_container_pool.pop()

        if container.state != "Idle" or container.current_request is not None:
            print(f"FATAL ERROR: {self.env.now:.2f} - Retrieved container {container} is not idle. Discarding it.")
            exit(1)
            
        container.idle_since = -1  
        request.assigned_cluster = cluster_name 
        if container.idle_timeout_process and not container.idle_timeout_process.triggered:
            if Variables.VERBOSE:
                print(f"{self.env.now:.2f} - Cancelling idle timeout for reused {container}")
            container.idle_timeout_process.interrupt()
            container.idle_timeout_process = None  

        container.current_request = request
        return container