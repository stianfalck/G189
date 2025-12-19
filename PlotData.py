import matplotlib.pyplot as plt
import numpy as np
from scipy.optimize import curve_fit
import os






input_directory = r"C:\Users\stian\Documents\Skole\3. semester\Programmering\MicroPython\.venv\TubeAnalyzer\Måledata"
files = os.listdir(input_directory)

out_dir = r"Tube analyzer\Plots"
os.makedirs(out_dir, exist_ok=True)


# - get data from files in input_directory
for entry in files:

    # reset variables for next plot
    x = []
    y = []
    tube_index = 0
    best_balance = 0
    pot_a_pos = 0
    pot_b_pos = 0
    full_path = input_directory + "/" + entry

    with open(full_path, "r") as file:
        in_measurements = False
        for line in file:
            line = line.strip()
            if line == "MEASUREMENT DATA":
                in_measurements = True
                next(file)
                continue
            # fetch tube metadata from .csv
            if line.startswith("tube_index:"):
                tube_index = line.split(":")[1].strip()
            if line.startswith("pos_a_pct:"):
                pot_a_pos = line.split(":")[1].strip()
            if line.startswith("pos_b_pct"):
                pot_b_pos = line.split(":")[1].strip()
            if line.startswith("lowest_pot_bal_val_dB:"):
                best_balance = line.split(":")[1].strip()
                
            # add x/y data to arrays if program is reading measurement data
            if in_measurements:
                content = line.split(",")
                x.append(int(content[0])*(-10/4096))
                y.append(int(content[1])*(3.3/65535))
        
    


    x = np.array(x)
    y = np.array(y)



    # get biggest data entry (y-axis)
    y_max = np.max(y)
    y_rel_max = round(20*np.log10(y_max/2), 2) # calculate gain dB compared to 2V

    y_dB = 20*np.log10(y/np.max(y)) # normalize to 0dB

    fig, ax = plt.subplots(figsize=(6, 6))


    # plot the stuff, add text
    transform = ax.get_xaxis_transform()
    ax.plot(x, y_dB)
    ax.text(x=-10, y=-0.3, s=f"""Gain: {y_rel_max}dB ({round(y_max, 2)}V rel. 2V)
            PotA: {pot_a_pos}%
            PotB: {pot_b_pos}%
            Best balance: {best_balance}dB""", 
            transform=transform, ha="left", va="center")
    plt.xlabel("Grid voltage (V)")
    plt.ylabel("Signal output (dB, rel max)")
    plt.title(f"Tube #{tube_index} gain characteristics") # Use tube ID from metadata
    plt.grid(True)
    plt.subplots_adjust(bottom=0.4) #prevent text cutoff at bottom of plot

    ax.set_ylim(-30, 0) # set y-xis to always be 0 to -40dB
    
    plt.savefig(os.path.join(out_dir, f"tube_{tube_index}.png"), dpi=300) # save the plot
    plt.close()

