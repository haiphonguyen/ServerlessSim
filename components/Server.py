import simpy
import random
import Variables 
from components.Container import Container

class Server:
    def __init__(self, env, cluster, server_id, config):
        self.env = env
        self.id = server_id
        self.cluster = cluster
        self.cpu_capacity = config['server_cpu'] 
        self.ram_capacity = config['server_ram'] 
        self.power_max = config['power_max']  
        self.power_min = config['power_min'] 
        self.cpu_reserve = self.cpu_capacity
        self.ram_reserve = self.ram_capacity
        self.cpu_real = self.cpu_capacity
        self.ram_real = self.ram_capacity
        self.containers = [] 

    def __str__(self):
        return (f"Server_{self.id}("
                f"CPU_Reserve:{self.cpu_reserve:.1f}/{self.cpu_capacity:.1f}, "
                f"RAM_Reserve:{self.ram_reserve:.1f}/{self.ram_capacity:.1f}, "
                f"CPU_Real:{self.cpu_real:.1f}/{self.cpu_capacity:.1f}, "
                f"RAM_Real:{self.ram_real:.1f}/{self.ram_capacity:.1f})")

    def has_capacity(self, cpu_demand, ram_demand, cpu_warm, ram_warm):
        return self.cpu_reserve >= cpu_demand and self.ram_reserve >= ram_demand and self.cpu_real >= cpu_warm and self.ram_real >= ram_warm
    
    def allocate_resources(self, delta_cpu, delta_ram):
        if self.cpu_real >= delta_cpu and self.ram_real >= delta_ram:
            self.cpu_real -= delta_cpu
            self.ram_real -= delta_ram
            return True
        return False

    def spawn_container_process(self, system, request):
        if Variables.VERBOSE:
            print(f"{self.env.now:.2f} - Attempting to acquire resources on {self} for {request}...")

        try:
            if self.cpu_reserve < request.cpu_demand or self.ram_reserve < request.ram_demand or \
               self.cpu_real < request.cpu_warm or self.ram_real < request.ram_warm:
                print(f"{self.env.now:.2f} - Resource check failed just before acquiring on {self} for {request}.")
                self.env.exit(None) 

            if Variables.VERBOSE:
                print(f"{self.env.now:.2f} - Server before spawn: {self}")

            self.cpu_real -= request.cpu_warm
            self.ram_real -= request.ram_warm
            self.cpu_reserve -= request.cpu_demand
            self.ram_reserve -= request.ram_demand

            if Variables.VERBOSE:
                print(f"{self.env.now:.2f} - Server after spawn: {self}")
            
            base_spawn_time = Variables.APPLICATIONS[request.app_id]["base_spawn_time"]
            spawn_time_mean = base_spawn_time * self.cluster.spawn_time_factor
            
            spawn_time_real = random.expovariate(1.0/spawn_time_mean)
            if Variables.VERBOSE:
                print(f"{self.env.now:.2f} - Spawning container on {self.cluster.name} cluster")
                print(f"{self.env.now:.2f} - Waiting {spawn_time_real:.2f} time units for container to spawn...")
            yield self.env.timeout(spawn_time_real)

            request.spawn_time = spawn_time_real
            request.assigned_cluster = self.cluster.name
            container = Container(self.env, system, self.cluster, self, request)
            self.containers.append(container) 
            if Variables.VERBOSE:
                print(f"{self.env.now:.2f} - Spawn Complete: Created {container}")
            
            return container 

        except Exception as e: 
            print(f"ERROR: {self.env.now:.2f} - Unexpected error during spawn for {request} on {self}: {e}") 
            exit(1)
    
    def is_ON(self):
        return self.cpu_real < self.cpu_capacity - 1 and self.ram_real < self.ram_capacity - 1
    
    def get_power(self):
        if self.is_ON():
            return self.power_min + (self.power_max - self.power_min) * (1 - (self.cpu_real / self.cpu_capacity))
        else:
            return 0