from components.Server import Server
import Variables 

class Cluster:
    def __init__(self, env, config=None):
        self.env = env           
        self.name = config["name"]         
        self.servers = [Server(env, self, i, config) for i in range(config["num_servers"])]
        self.node = config["node"] 
        self.num_servers = len(self.servers)
        self.total_cpu_capacity = self.servers[0].cpu_capacity * self.num_servers
        self.total_ram_capacity = self.servers[0].ram_capacity * self.num_servers
        self.update_period = 10.0  
        self.last_resource_update = 0.0
        self.total_cpu_usage_area = 0.0  
        self.total_ram_usage_area = 0.0  
        self.total_cpu_reserve_area = 0.0 
        self.total_ram_reserve_area = 0.0  
        self.total_cpu_capacity = 0.0  
        self.total_ram_capacity = 0.0  
        self.total_energy_usage_area = 0.0  

        self.spawn_time_factor = config.get('spawn_time_factor', 1.0) 
        self.processing_time_factor = config.get('processing_time_factor', 1.0) 

    def get_utilization(self):
        result = []
        used_cpu_real = sum(server.cpu_capacity - server.cpu_real for server in self.servers)
        used_ram_real = sum(server.ram_capacity - server.ram_real for server in self.servers)
        used_cpu_reserve = sum(server.cpu_capacity - server.cpu_reserve for server in self.servers)
        used_ram_reserve = sum(server.ram_capacity - server.ram_reserve for server in self.servers)
        
        result.append(used_cpu_real / self.total_cpu_capacity)
        result.append(used_ram_real / self.total_ram_capacity)
        result.append(used_cpu_reserve / self.total_cpu_capacity)
        result.append(used_ram_reserve / self.total_ram_capacity)
        return result
    
    def get_power(self):
        total_power = sum(server.get_power() for server in self.servers)
        return total_power
    
    def update_resource_stats(self):
        current_time = self.env.now
        if current_time >= Variables.METRIC_RECORDED_TIME and (current_time - self.last_resource_update) >= self.update_period:
            time_delta = current_time - self.last_resource_update
            current_cpu_usage = sum(server.cpu_capacity - server.cpu_real for server in self.servers)
            current_ram_usage = sum(server.ram_capacity - server.ram_real for server in self.servers)
            current_power_usage = sum(server.get_power() for server in self.servers)
            self.total_cpu_usage_area += time_delta * current_cpu_usage
            self.total_ram_usage_area += time_delta * current_ram_usage
            self.total_energy_usage_area += time_delta * current_power_usage
            self.last_resource_update = current_time

    def get_mean_cpu(self, result_type, resource_type='usage'):
        if result_type == 'cluster':
            if resource_type == 'usage':
                return self.total_cpu_usage_area / (self.env.now)
            else:
                return self.total_cpu_reserve_area / (self.env.now)
        else:
            if resource_type == 'usage':
                return self.total_cpu_usage_area / (self.env.now*self.total_cpu_capacity)
            else:
                return self.total_cpu_reserve_area / (self.env.now*self.total_cpu_capacity)
        
    def get_mean_ram(self, result_type, resource_type='usage'):
        if result_type == 'cluster':
            if resource_type == 'usage':
                return self.total_ram_usage_area / (self.env.now)
            else:
                return self.total_ram_reserve_area / (self.env.now)
        else:
            if resource_type == 'usage':
                return self.total_ram_usage_area / (self.env.now*self.total_ram_capacity)
            else:
                return self.total_ram_reserve_area / (self.env.now*self.total_ram_capacity)
    
    def get_mean_power(self, type='cluster'):
        if type == 'cluster':
            return self.total_energy_usage_area / (self.env.now)
        else:
            return self.total_energy_usage_area / (self.env.now*len(self.servers))