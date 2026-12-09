import numpy as np
import matplotlib.pyplot as plt
import os
from operator import itemgetter
def process_passes():
    n_passes = [10,25,50,100, 150, 200, 300]
    l_valores = []
    with open("./output_passes/process_results.data", "w") as f:
        f.write("n_passes mean std median\n")
    for n_pass in n_passes:
        # n_files = 5
        # if n_pass == 300:
        #     n_files = 10
        for i in range(5):
            l_mediciones = []
            f_name = f"./output_passes/m_{n_pass}_{i}.data"

            if os.path.exists(f_name):
                with open(f_name,"r") as f:
                    for l in f.readlines():
                        _aux = float(l.replace("\n",""))
                        l_mediciones.append(_aux)
        
                _v_med : np.ndarray = np.array(l_mediciones)
                mean_val = _v_med.mean()
                median_val = np.median(_v_med)
                std_val = _v_med.std()
                l_valores.append(_v_med)

                with open("./output_passes/process_results.data","a") as f:
                    f.write(f"{n_pass} {mean_val} {std_val} {median_val}\n")

    # X_uniform = np.linspace(0, len(res[0]) - 1, len(res[0]))
    plt.boxplot(l_valores)
    plt.xticks(np.arange(1, len(n_passes) + 1), n_passes)
    # plt.xticks(X_uniform, res[0])

    plt.style.use('bmh')
    plt.rcParams['axes.facecolor'] = 'white'
    plt.rcParams['savefig.facecolor'] = 'white'
    plt.grid(True)
    plt.legend()
    plt.xlabel("Passes")
    plt.ylabel("t(s)")
    plt.savefig("./output_passes/plot_box.png",dpi=300)
    plt.cla()
    plt.clf()
def process_default():
    l_opt = ["_O0", "_O1", "_O2", "_O3", "_Os", "_Oz"]

    with open("./output_default_opt/process_results.data", "w") as f:
        f.write("opt mean std median\n")
    _j = 0
    l_valores = []
    for opt in l_opt:
        l_mediciones = []
        for i in range(4):
            f_name = f"./output_default_opt/measures{opt}_{_j}_{i}.data"


            with open(f_name,"r") as f:
                for l in f.readlines()[100:1100]:
                    # print("uwu")
                    _aux = float(l.replace("\n",""))
                    l_mediciones.append(_aux)
        
        _v_med : np.ndarray = np.array(l_mediciones)
        mean_val = _v_med.mean()
        median_val = np.median(_v_med)
        std_val = _v_med.std()
        _j+=1
        l_valores.append(_v_med)



        with open("./output_default_opt/process_results.data","a") as f:
            f.write(f"{opt[1:]} {mean_val} {std_val} {median_val}\n")

    # X_uniform = np.linspace(0, len(res[0]) - 1, len(res[0]))
    plt.boxplot(l_valores)
    plt.xticks(np.arange(1, len(l_opt) + 1), l_opt)
    # plt.xticks(X_uniform, res[0])

    plt.style.use('bmh')
    plt.rcParams['axes.facecolor'] = 'white'
    plt.rcParams['savefig.facecolor'] = 'white'
    plt.grid(True)
    plt.legend()
    plt.xlabel("Passes")
    plt.ylabel("t(s)")
    plt.savefig("./output_default_opt/plot_box.png",dpi=300)
    plt.cla()
    plt.clf()
                            

def plot_MO(path_base : str):
    l_valores = []
    i = 0
    f_name = f"{path_base}m_{i}.data"
    l_passes = []
    while os.path.exists(f_name):
        l_mediciones = []
        with open(f_name,"r") as f:
            l_passes.append(len(eval(f.readline().replace("\n",""))))
            for l in f.readlines():
                # print("uwu")
                _aux = float(l.replace("\n",""))
                l_mediciones.append(_aux)
        
        _v_med : np.ndarray = np.array(l_mediciones)
        i+=1
        f_name = f"{path_base}m_{i}.data"
        l_valores.append(_v_med)

    res = [list(x) for x in zip(*sorted(zip(l_passes, l_valores),
                                            key = itemgetter(0)))]
    plt.boxplot(res[1])
    plt.xticks(np.arange(1, len(res[0]) + 1,1), res[0],rotation=60)
    # plt.xticks(X_uniform, res[0])

    plt.style.use('bmh')
    plt.rcParams['axes.facecolor'] = 'white'
    plt.rcParams['savefig.facecolor'] = 'white'
    plt.grid(True)
    plt.legend()
    plt.xlabel("Passes")
    plt.ylabel("t(s)")
    plt.savefig(f"{path_base}plot_box.png",dpi=300)
    plt.cla()
    plt.clf()
                        
if __name__ == "__main__":
    process_passes()

    process_default()

    # plot_MO("./output_pareto_MO_NSGA/")
    # plot_MO("./output_pareto_MO_CELL/")
    # plot_MO("./output_pareto_meta_GA/")