from machine import Pin
from time import sleep


class ULN2003:
    def __init__(self, pins) -> None:
        # Ensure the passed lins of pins is acceptable
        if not isinstance(pins, (list, tuple)):
            raise TypeError("'pins' must be list or tuple")
        if not all(isinstance(p, Pin) for p in pins):
            raise TypeError("All items in pins must be machine.Pin objects")
        if len(pins) != 4:
            raise ValueError("ULN2003 requires exactly 4 pins")

        self.PINS = pins

        # SEQ is a list of 4 bit commands. Each of the 4 connected pins will be assigned one bit as follows:
        #       pin: 4, 3, 2, 1
        self.SEQ = [(0, 0, 0, 1),
                    (0, 0, 1, 1),
                    (0, 0, 1, 0),
                    (0, 1, 1, 0),
                    (0, 1, 0, 0),
                    (1, 1, 0, 0),
                    (1, 0, 0, 0),
                    (1, 0, 0, 1)
                    ]
        self.command_index = 0
        self.step_counter = 0

    
    # step() iterates over each pin and assigns it's corresponding command value from SEQ,
    # depending on the current command index (0-7).
    def step(self, direction=1, delay=0.001):
        if direction not in (1, -1):
            raise ValueError("direction must be either 1 or -1")
        if delay < 0.001:
            raise ValueError("delay argument must be at least 0.001")
        for pin, val in zip(self.PINS, self.SEQ[self.command_index]):
            pin.value(val)
        self.command_index = (self.command_index + direction) % len(self.SEQ)
        self.step_counter += direction
        sleep(delay)
        
    # Set all pins low to avoid overheating of stepper motor
    def stop(self):
        for pin in self.PINS:
            pin.value(0)


    def rotate(self, steps=0, direction=1, delay=0.001):
        steps = abs(steps)
        for _ in range(steps):
            self.step(direction, delay)
        self.stop()

    def moveTo(self, current_pos, target_pos):
        if current_pos > target_pos:
            direction = -1
        else: 
            direction = 1

        steps = abs(target_pos-current_pos)

        self.rotate(steps, direction)
    
    def resetStepCounter(self):
        self.step_counter = 0

            

"""
pins = [Pin(9, Pin.OUT),
        Pin(8, Pin.OUT),
        Pin(7, Pin.OUT),
        Pin(6, Pin.OUT)
       ]

stepper = ULN2003(pins)

stepper.rotate(steps=2048)
sleep(0.2)
stepper.rotate(steps=2048, direction=-1)

"""