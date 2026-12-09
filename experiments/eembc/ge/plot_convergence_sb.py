# 001 001 [37, 24, 29, 24, 22, 76, 46, 80, 35, 36, 28, 10, 39, 70, 81, 4, 71, 71, 5, 4, 72, 56, 16, 41, 58, 46, 60, 15, 8, 13, 36, 62, 4, 66, 28, 62, 46, 78, 15, 79, 46, 8, 27, 5, 14, 28, 30, 62, 28, 72, 18, 5, 54, 7, 2, 55, 37, 16, 49, 40, 27, 78, 32, 32, 30, 24, 29, 17, 35, 33, 82, 1, 76, 59, 63, 21, 60, 33, 13, 21, 28, 38, 29, 85, 32, 27, 51, 26, 44, 72, 22, 77, 14, 5, 72, 39, 40, 18, 25, 79, 75, 60, 29, 59, 0, 45, 83, 39, 26, 79, 71, 75, 37, 0, 83, 59, 85, 31, 59, 79, 44, 34, 49, 70, 63, 85, 24, 13, 69, 38, 45, 53, 15, 73, 48, 61, 34, 79, 55, 82, 4, 67, 6, 2, 32, 82, 20, 4, 23, 52, 29, 43, 83, 40, 64, 1, 25, 59, 38, 66, 39, 58, 31, 43, 32, 76, 14, 44, 11, 30, 78, 69, 27, 19, 80, 64, 62, 62, 15, 10, 25, 60, 37, 39, 81, 77, 75, 32, 81, 59, 13, 5, 3, 21, 10, 68, 52, 14, 56, 82, 76, 15, 53, 85, 31, 18, 47, 73, 11, 10, 58, 16, 60, 35, 19, 62, 17, 83, 63, 53, 9, 5, 75, 80, 56, 21, 33, 49, 54, 3, 19, 17, 70, 9, 52, 63, 87, 30, 60, 56, 17, 50, 24, 35, 43, 30, 27, 61, 14, 61, 44, 50, 86, 56, 64, 37, 6, 46, 4, 1, 7, 39, 4, 41, 76, 83, 30, 11, 35, 67, 20, 9, 34, 27, 46, 72, 86, 55, 2, 60, 58, 78, 16, 16, 28, 43, 46, 44, 48, 72, 43, 71, 41, 44, 60, 59, 53, 52, 14, 52] 1.0628104209899902

import matplotlib.pyplot as plt
import os
import seaborn as sns
import numpy as np
import json
import pandas as pd
def plot_dict(d_results : dict, name : str):
    generations = list(d_results.keys())
    fitness_values = list(d_results.values())
    # Plotting the convergence diagram
    fig = plt.figure(figsize=(10, 6))
    for gen, fitness in zip(generations, fitness_values):
        plt.plot([gen] * len(fitness), fitness, 'b.', alpha=0.1)

    # Plotting the average fitness across generations
    # avg_fitness = [sum(fitness) / len(fitness) for fitness in fitness_values]
    avg_fitness = [np.median(fitness) for fitness in fitness_values]
    plt.plot(generations, avg_fitness, 'r-', label='Median')

    # Adding labels and title
    plt.xlabel('Generation')
    plt.ylabel(name)
    # plt.title('Metamerics Multi-Objective Convergence')
    plt.legend()
    plt.style.use('bmh')
    plt.rcParams['axes.facecolor'] = 'white'
    plt.rcParams['savefig.facecolor'] = 'white'
    plt.grid(True)
    plt.tight_layout()
    # Show the plot
    plt.savefig("./results/convergence/convergence_{}_{}.jpg".format(f_name.split("/")[-1].split("_")[-1].split(".")[0], name), dpi = 300)
    plt.cla()
    plt.clf()
    plt.close(fig)


def extract_global_convergence(d_results : dict, name : str):
    generations = list(d_results.keys())
    fitness_values = list(d_results.values())

    avg_fitness = [np.median(fitness) for fitness in fitness_values]
    std_fitness = [np.std(fitness) for fitness in fitness_values]

    return generations, avg_fitness,std_fitness

def plot_global_convergence(d_fitness: dict, name : str, label_y : str, opt_fit : bool, base_path_extra : str):
    val_oz = 1.903
    avg_fitness = []
    avg_std = []
    p_25 = []
    p_75 = []
    generations = []
    for val in d_fitness.keys():
        generations.append(val+1)
        print(len(d_fitness[val]))
        if opt_fit:
            avg_fitness.append(100*(1-np.median(d_fitness[val])/val_oz))
            p_25.append(100*(1-np.percentile(d_fitness[val], 25)/val_oz))
            p_75.append(100*(1-np.percentile(d_fitness[val], 75)/val_oz))
        else:
            avg_fitness.append(np.median(d_fitness[val])/val_oz)
            p_25.append(np.percentile(d_fitness[val], 25)/val_oz)
            p_75.append(np.percentile(d_fitness[val], 75)/val_oz)


    plt.cla()
    plt.clf()
    fig = plt.figure(figsize=(10, 6))
    plt.style.use('bmh')
    plt.rcParams['axes.facecolor'] = 'white'
    plt.rcParams['savefig.facecolor'] = 'white'
    plt.grid(True)
    plt.plot(generations, avg_fitness, 'b-', label='Median')

    plt.fill_between(generations, 
                 p_25, 
                 p_75, 
                 color='blue', alpha=0.3, label='Area under 25 and 75 percentile')
    # Adding labels and title
    plt.xlabel('Generation')
    plt.ylabel(label_y)
    # plt.title('Metamerics Multi-Objective Convergence')
    plt.legend(prop = { "size": 10 })
    plt.tight_layout()
    # Show the plot
    plt.savefig("./results{}/convergence_global_{}.jpg".format(base_path_extra,name), dpi = 300)
    plt.cla()
    plt.clf()
    plt.close(fig)


def plot_convergence(d_fitness : dict, d_passes : dict, f_name : str):
    with open(f_name,"r") as f:
        for l in f.readlines()[1:]:
            split_l = l.split(" ")
            epoch = (int(split_l[0]) - 1) 
            fitness= float(split_l[2])
            passes= int(split_l[4])
            if fitness < 5:
                # print(passes)
                if not epoch in d_fitness:
                    d_fitness[epoch] = []
                    d_passes[epoch] = []
                d_fitness[epoch].append(fitness)
                d_passes[epoch].append(passes)

def main_conver(base_path_extra : str):
    base_path = f"./output{base_path_extra}"
    archivos_con_solutions = []

    for f_name in os.listdir(base_path):
        if "solutions" in f_name:
            archivos_con_solutions.append(f"{base_path}/{f_name}")
            print(f_name)
    
    l_median_fitness = [] 
    l_median_passes = []
    l_std_fitness = []
    l_std_passes = []

    d_fitness = {}
    d_passes = {}

    for f_name in archivos_con_solutions:
        print(f_name)
        plot_convergence(d_fitness, d_passes,f_name)
    plot_global_convergence(d_fitness, "Fitness", "% Runtime improvement over -O0", True, base_path_extra)
    plot_global_convergence(d_passes, "Passes", "Passes", False, base_path_extra)

def plot_all_converg(d_fitness: dict, opt_fit : bool, color_brief : str, color : str, legend_label :str):
    val_oz = 1.903
    # with open('fitness.json', 'w') as fp:
    #     json.dump(d_fitness, fp)
    df = pd.DataFrame(d_fitness.items(), columns=['Generacion', 'Fitness'])
    df = df.explode('Fitness', ignore_index=True)
    if opt_fit:
        df['Fitness'] = 100 * (1 - df['Fitness']/val_oz)
        f_name = f"{legend_label}_fitness.csv"
    else:
        f_name = f"{legend_label}_passes.csv"
    
    df.to_csv(f_name)
    
    sns.lineplot(df, x="Generacion", y ="Fitness", label=f"{legend_label} - Median", linewidth=1)

    


def main_conver_global(opt : bool):

    if opt:
        ylabel = "% Runtime improvement over -O0"
        name = "fitness"
    else:
        ylabel = "Passes"
        name = "passes"

    
    l_base_paths = ["", "_simple", "_crossB_bloque", "_crossB_simple"]
    l_labels = ["5-P", "1-P", "5-P Block Cross", "1-P Block Cross"]
    l_colors = ["cyan", "red", "green", "magenta"]
    l_colors_brief = ["c", "r", "g", "m"]

    plt.cla()
    plt.clf()
    fig = plt.figure(figsize=(10, 6))
    plt.style.use('bmh')
    plt.rcParams['axes.facecolor'] = 'white'
    plt.rcParams['savefig.facecolor'] = 'white'
    plt.grid(True)
    i = 0
    for _base_path in l_base_paths:
        base_path = f"./output{_base_path}"
        archivos_con_solutions = []

        for f_name in os.listdir(base_path):
            if "solutions" in f_name:
                archivos_con_solutions.append(f"{base_path}/{f_name}")
                print(f_name)
        d_fitness = {}
        d_passes = {}

        for f_name in archivos_con_solutions:
            print(f_name)
            plot_convergence(d_fitness, d_passes,f_name)


        # d_fitness: dict, opt_fit : bool, color_brief : str, color : str
        if opt:
            plot_all_converg(d_fitness, opt, l_colors_brief[i], l_colors[i], l_labels[i])
        else:
            plot_all_converg(d_passes, opt, l_colors_brief[i], l_colors[i], l_labels[i])

        i+=1
    # plot_global_convergence(d_passes, "Passes", "Passes", False, base_path_extra)
    # plt.title('Metamerics Multi-Objective Convergence')
    # if not opt:
    #     plt.yticks(np.arange(10,41,5))
    if opt:
        plt.yticks(np.arange(-60,61,20))
    else:
        plt.yticks(np.arange(10,81,10))
    plt.xlabel('Generation')
    plt.ylabel(ylabel)
    plt.legend(prop = { "size": 10 })
    plt.tight_layout()
    # Show the plot
    plt.savefig("./convergence_global_{}.pdf".format(name), dpi = 300)
    plt.cla()
    plt.clf()
    plt.close(fig)


if __name__ == "__main__":
    main_conver_global(True)
    main_conver_global(False)
    # main_conver("")
    # main_conver("_simple")
    # main_conver("_crossB_simple")
    # main_conver("_crossB_bloque")
        # l_median_fitness.append(_l_median_fitness)
        # l_median_passes.append(_l_median_passes)
        # l_std_fitness.append(_l_std_fitness)
        # l_std_passes.append(_l_std_passes)
    # print(archivos_con_solutions)
    # for i in range(30):
    #     f_name = "solutions_200_200_{}.data".format(i)
    #     plot_convergence(f_name)