import random
from scheduling.Scheduler import Scheduler

class FirstFitScheduler(Scheduler):
    def __init__(self, env, cluster, idle_timeout_cluster, verbose=False):
        super().__init__(env, cluster, idle_timeout_cluster)
        self._stats = {
            'placement_attempts': 0,
            'placement_successes': 0,
            'placement_failures': 0,
            'timeouts_set': 0
        }
    
    def find_server_for_spawn(self, request):
        self._stats['placement_attempts'] += 1
        for server in self.cluster.servers:
            if server.has_capacity(request.cpu_demand, request.ram_demand, 
                                   request.cpu_warm, request.ram_warm):
                self._stats['placement_successes'] += 1
                return server
        
        self._stats['placement_failures'] += 1
        return None
    
    def calculate_idle_timeout(self, container):
        return random.expovariate(1.0/self.idle_timeout_cluster[container.app_id])
    
    def get_stats(self):
        stats = self._stats.copy()
        if stats['placement_attempts'] > 0:
            stats['placement_success_rate'] = stats['placement_successes'] / stats['placement_attempts']
        else:
            stats['placement_success_rate'] = 0
        return stats