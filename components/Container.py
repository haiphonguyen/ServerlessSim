import itertools
import simpy 
import random
import Variables 

class Container:
    id_counter = itertools.count()

    def __init__(self, env, system, cluster, server, request):
        self.env = env
        self.state = "Assigned" 
        self.id = next(Container.id_counter)
        self.system = system 
        self.server = server
        self.cluster = cluster
        self.cpu_alloc = request.cpu_warm
        self.ram_alloc = request.ram_warm
        self.cpu_reserve = request.cpu_demand
        self.ram_reserve = request.ram_demand
        self.current_request = request  
        self.time_out = None  
        self.idle_since = -1
        self.idle_timeout_process = None 
        self.app_id = request.app_id 

    def __str__(self):
        state = f"Serving {self.current_request.id}" if self.current_request else f"Idle since {self.idle_since:.2f}"
        app_info = f" [App: {self.app_id}]" if self.app_id else ""
        return f"Cont_{self.id}(on Srv_{self.server.id}, State: {state}){app_info}"

    def scale_up_resource(self):
        if not self.current_request:
            print(f"ERROR: {self.env.now:.2f} - scale_for_request called for {self} with no request!")
            return False
            
        request = self.current_request
        delta_cpu = request.cpu_demand - self.cpu_alloc
        delta_ram = request.ram_demand - self.ram_alloc
        if Variables.VERBOSE:
            print(f"{self.env.now:.2f} - {self} request asks for more resources (+CPU:{delta_cpu:.1f}, +RAM:{delta_ram:.1f})")
        
        self.cluster.update_resource_stats()
        try:            
            if not self.server.allocate_resources(delta_cpu, delta_ram):
                print(f"{self.env.now:.2f} - ERROR: Insufficient resources on {self.server} for {request}")
                exit(1)
            
            if Variables.VERBOSE:
                print(f"{self.env.now:.2f} - {self} allocated resources (CPU:{delta_cpu:.1f}, RAM:{delta_ram:.1f}) for {request} on {self.server}")
            
            self.cpu_alloc = request.cpu_demand
            self.ram_alloc = request.ram_demand
            request.start_service_time = self.env.now
            return True
        
        except Exception as e:
            print(f"{self.env.now:.2f} - ERROR in scale_for_request: {e}")
            self.state = "Idle"
            self.current_request = None
            return False

    def scale_down_resource(self):
        if not self.current_request:
            print("FATAL ERROR: Container Class: release_request called with no current request!")
            exit(1) 
        
        try:
            delta_cpu = self.cpu_alloc - self.current_request.cpu_warm
            delta_ram = self.ram_alloc - self.current_request.ram_warm

            if(delta_cpu <= 0 or delta_ram <= 0):
                print(f"FATAL ERROR: {self.env.now:.2f} - {self} trying to release more resources than allocated (CPU:{delta_cpu:.1f}, RAM:{delta_ram:.1f})")
                exit(1)
                
            self.cluster.update_resource_stats()
            self.server.cpu_real += delta_cpu
            self.server.ram_real += delta_ram
            if(self.server.cpu_real > self.server.cpu_capacity or self.server.ram_real > self.server.ram_capacity):
                print(f"FATAL ERROR: {self.env.now:.2f} - {self} released more resources than server capacity")
                exit(1)
        except Exception as e:
            print(f"FATAL ERROR: releasing resources for {self}: {e}")
            exit(1)

        self.cpu_alloc = self.current_request.cpu_warm
        self.ram_alloc = self.current_request.ram_warm

    def remove_container(self):
        if Variables.VERBOSE:
            print(f"{self.env.now:.2f} - {self} releasing resources (CPU:{self.cpu_alloc:.1f}, RAM:{self.ram_alloc:.1f}) from {self.server}")
        
        self.cluster.update_resource_stats()
        self.server.cpu_real += self.cpu_alloc
        self.server.ram_real += self.ram_alloc
        self.server.cpu_reserve += self.cpu_reserve
        self.server.ram_reserve += self.ram_reserve
        
        if(self.server.cpu_real > self.server.cpu_capacity or self.server.ram_real > self.server.ram_capacity):
            print(f"FATAL ERROR: {self.env.now:.2f} - {self} released more resources than server capacity")
            exit(1)

    def process_request(self):
        if self.current_request.waiting_start_time != -1:
            self.current_request.waiting_time = self.env.now - self.current_request.waiting_start_time
        
        scaling_result = self.scale_up_resource()
        
        if not scaling_result:
            print(f"{self.env.now:.2f} - ERROR: {self} failed to scale for {self.current_request}. Aborting service.")
            exit(1) 

        self.state = "Active"
        self.current_request.state = "Running"
        if Variables.VERBOSE:
            print(f"{self.env.now:.2f} - {self.current_request} state changed to Running")

        service_rate = Variables.APPLICATIONS[self.current_request.app_id]["service_rate"]
        self.current_request.processing_time = random.expovariate(service_rate)*self.cluster.processing_time_factor
        
        if Variables.VERBOSE:
            print(f"{self.env.now:.2f} - {self.current_request} starting service in {self}.")
        yield self.env.timeout(self.current_request.processing_time)
        if Variables.VERBOSE:
            print(f"{self.env.now:.2f} - {self.current_request} completed service time.")

        self.current_request.state = "Finished"
        self.scale_down_resource() 

    def idle_lifecycle(self):
        self.state = "Idle"
        self.idle_since = self.env.now
        self.current_request = None
        
        self.system.app_idle_containers[self.cluster.name][self.app_id].append(self)

        if Variables.VERBOSE:
            print(f"{self.env.now:.2f} - {self} is now idle. Starting idle timeout.")
        try:            
            yield self.env.timeout(self.time_out)
            if Variables.VERBOSE:
                print(f"{self.env.now:.2f} - Idle timeout reached for {self}. Removing it.")
            Variables.request_stats['containers_removed_idle'] += 1
            Variables.app_stats[self.app_id]['containers_removed_idle'] += 1
            
            self.state = "Dead" 

            if self in self.server.containers:
                self.server.containers.remove(self)
            
            self.system.app_idle_containers[self.cluster.name][self.app_id].remove(self)
            self.remove_container()

        except simpy.Interrupt:
            if Variables.VERBOSE:
                print(f"{self.env.now:.2f} - {self} reused before idle timeout. Interrupt received.")