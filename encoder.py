import machine
import time
import gc


class RotaryEncoder:
    def __init__(self, pin_s1, pin_s2, pin_key):
        
        gc.enable()

        self.pin_a = machine.Pin(pin_s1, machine.Pin.IN, machine.Pin.PULL_UP)
        self.pin_b = machine.Pin(pin_s2, machine.Pin.IN, machine.Pin.PULL_UP)
        self.pin_c = machine.Pin(pin_key, machine.Pin.IN, machine.Pin.PULL_UP)

        self.rotation = 0
        self.prev_pos = self.rotation

        self.button_state = False
        self.cur_button = self.pin_c.value()
        self.prev_button = self.cur_button

        self.last_time = 0
        self.DEBOUNCE_DELAY = 5

        self.states = {
            (1,0): -1,
            (0,1): 1
        }
        self.current_ab_state = (self.pin_a.value(), self.pin_b.value())
        self.prev_ab_state = (self.pin_a.value(), self.pin_b.value())
    

    def _debounce(self):
        # Wait a bit to debounce encoder switches 
        current_time = time.ticks_ms()
        if current_time - self.last_time < self.DEBOUNCE_DELAY:
            return
        self.last_time = current_time
    

    def _poll_button(self):
        self._debounce()
        self.cur_button = self.pin_c.value()

        # Detect falling edge: HIGH (1) -> LOW (0)
        if self.prev_button == 1 and self.cur_button == 0:
            self.button_state = True
        else:
            self.button_state = False

        # Update previous state
        self.prev_button = self.cur_button

        return self.button_state

        
    def _get_rotation(self):
        
        # Read current state
        a_val = self.pin_a.value()
        b_val = self.pin_b.value()
        self.current_ab_state = (a_val, b_val)

        # Detect falling edge on A or B
        a_falling = self.prev_ab_state[0] == 1 and a_val == 0
        b_falling = self.prev_ab_state[1] == 1 and b_val == 0

        if a_falling or b_falling:
            self._debounce()
            # Decide rotation direction
            if a_val != b_val:
                self.rotation = self.states[self.current_ab_state]
            else:
                self.rotation = 0  # rest position

        else:
            # No movement or rising edge
            self.rotation = 0

        # Store previous state
        self.prev_ab_state = self.current_ab_state

        return self.rotation

# gather_input() will generate an input package (tuple) containing rotational data and button press data.
    def gather_input(self):
        button = self._poll_button()
        rotation = self._get_rotation()
        return (rotation, button)

