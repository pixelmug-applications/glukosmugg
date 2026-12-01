# Stand-in for the mug's BLE app service: records registrations, never connects.
class BleAppService:
    def __init__(self, app_id):
        self.app_id = app_id
        self.ready = False
        self.configs = {}
        self.commands = {}
        self.published = 0

    def on_connect(self, fn): self.connect_fn = fn
    def on_disconnect(self, fn): self.disconnect_fn = fn
    def set_state_provider(self, fn): self.state_fn = fn
    def config(self, name, fn): self.configs[name] = fn
    def command(self, name, fn): self.commands[name] = fn
    def start(self): pass
    def poll(self): pass
    def process_pending_config(self, max_items=1): pass
    def publish_state(self): self.published += 1
    def deinit(self): pass
