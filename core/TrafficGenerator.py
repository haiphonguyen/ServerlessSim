import Variables
import random
import itertools
from components.Request import Request

class TrafficGenerator:
    """Handles the generation of requests for the simulation."""
    def __init__(self, env, system, topology):
        self.env = env
        self.system = system
        self.topology = topology
        self.req_id_counter = itertools.count()

    def start(self):
        total_request = 0
        for app_id in Variables.APPLICATIONS:
            for node_id in self.topology.ingress_nodes:
                node_data = self.topology.graph.nodes[node_id]
                if random.random() * 100 < Variables.NODE_INTENSITY:
                    arrival_rate = round(node_data['population'] * Variables.TRAFFIC_INTENSITY)
                    total_request += arrival_rate
                    if arrival_rate > 0:
                        self.env.process(self.app_request_generator(app_id, node_id, arrival_rate))
        print(f"Total expected request arrival rate: {total_request}/time unit.")

    def app_request_generator(self, app_id, node_id, arrival_rate):
        app_config = Variables.APPLICATIONS[app_id]
        data_location = app_config["data_location"]
        while True:
            inter_arrival_time = random.expovariate(arrival_rate)
            yield self.env.timeout(inter_arrival_time)

            req_id = next(self.req_id_counter)
            arrival_time = self.env.now
            resource_demand = Variables.generate_app_demands(app_id)
            
            request = Request(req_id, arrival_time, resource_demand, node_id, data_node=data_location, app_id=app_id)
            
            self.system.update_start_statistics(request)
            if Variables.VERBOSE:
                print(f"{self.env.now:.2f} - Request Generated: {request}")

            self.env.process(self.system.handle_request(request))