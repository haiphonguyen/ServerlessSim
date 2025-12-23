import random
from scheduling.Scheduler import Scheduler

class BestFitScheduler(Scheduler):
    def __init__(self, env, cluster, idle_timeout_cluster=None, verbose=False, idle_timeout_mean=2.0, idle_timeout_factor=1.0):
        super().__init__(env, cluster, idle_timeout_cluster)
        self.idle_timeout_mean = idle_timeout_mean
        self.idle_timeout_factor = idle_timeout_factor
        self._stats = {
            'placement_attempts': 0,
            'placement_successes': 0,
            'placement_failures': 0,
            'timeouts_set': 0
        }
    
    def find_server_for_spawn(self, request):
        self._stats['placement_attempts'] += 1
        
        best_server = None
        min_remaining_capacity = float('inf')
        
        for server in self.cluster.servers:
            if server.has_capacity(request.cpu_demand, request.ram_demand, 
                                  request.cpu_warm, request.ram_warm):
                cpu_remaining_pct = server.cpu_reserve / server.cpu_capacity
                ram_remaining_pct = server.ram_reserve / server.ram_capacity
                avg_remaining = (cpu_remaining_pct + ram_remaining_pct) / 2
                
                if avg_remaining < min_remaining_capacity:
                    min_remaining_capacity = avg_remaining
                    best_server = server
        
        if best_server:
            self._stats['placement_successes'] += 1
        else:
            self._stats['placement_failures'] += 1
            
        return best_server
    
    def calculate_idle_timeout(self, container):
        self._stats['timeouts_set'] += 1
        total_containers = sum(len(server.containers) for server in self.cluster.servers)
        cpu_max = sum(server.cpu_capacity for server in self.cluster.servers) / container.cpu_alloc
        ram_max = sum(server.ram_capacity for server in self.cluster.servers) / container.ram_alloc
        max_possible = min(cpu_max, ram_max)
        
        if max_possible > 0:
            load_factor = total_containers / max_possible
            adjusted_mean = self.idle_timeout_mean * (1 - (load_factor * self.idle_timeout_factor))
            adjusted_mean = max(adjusted_mean, self.idle_timeout_mean * 0.1)
        else:
            adjusted_mean = self.idle_timeout_mean
            
        return random.expovariate(1.0/adjusted_mean)
    
    def get_stats(self):
        stats = self._stats.copy()
        if stats['placement_attempts'] > 0:
            stats['placement_success_rate'] = stats['placement_successes'] / stats['placement_attempts']
        else:
            stats['placement_success_rate'] = 0
        return stats