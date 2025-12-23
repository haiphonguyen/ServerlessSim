import abc
import Variables

class Scheduler(abc.ABC):
    """
    Abstract base class for container scheduling strategies.
    """
    
    def __init__(self, env, cluster, idle_timeout_cluster=None):
        self.env = env
        self.cluster = cluster
        self.idle_timeout_cluster = idle_timeout_cluster
        
    @abc.abstractmethod
    def find_server_for_spawn(self, request):
        pass
    
    @abc.abstractmethod
    def calculate_idle_timeout(self, container):
        pass
    
    def spawn_container_for_request(self, request, system):
        if Variables.VERBOSE:
            print(f"{self.env.now:.2f} - No idle container found for {request}. Attempting to spawn.")
        
        server = self.find_server_for_spawn(request)
        
        if server:
            if Variables.VERBOSE:
                print(f"{self.env.now:.2f} - Found potential {server} for spawning container for {request}")
            Variables.request_stats['container_spawns_initiated'] += 1
            Variables.app_stats[request.app_id]['container_spawns_initiated'] += 1
            
            container = yield self.env.process(server.spawn_container_process(system, request))
            container.time_out = self.idle_timeout_cluster[container.app_id]
            return True, container
        else:
            return False, None
    
    def get_stats(self):
        return {}