import matplotlib.pyplot as plt
from operator import itemgetter
import os

import copy
def obtain_pareto_front(Xs, Ys):
    pareto_front = []
    i = 0

    while i < len(Xs):
        j = 0
        is_better = True
        while j < len(pareto_front) and is_better:

            #Si lo mejora en todo, 
            if Xs[i] <= Xs[pareto_front[j]] and Ys[i] <= Ys[pareto_front[j]]:
                pareto_front.pop(j)
                j -= 1

            elif Xs[i] >= Xs[pareto_front[j]] and Ys[i] >= Ys[pareto_front[j]]:
                is_better = False

            j += 1
        
        if is_better:
            pareto_front.append(i)
        i += 1   
    return pareto_front

def plot_pareto_frontier(Xs, Ys, l_passes, iter, extra_path : str, tot_reps : int = 2):
    print("Hacemos plot")

    pareto_front = obtain_pareto_front(Xs,Ys)
    pf_X = [Xs[index] for index in pareto_front]
    pf_Y = [Ys[index] for index in pareto_front]
    pf_passes = set(tuple(copy.deepcopy(l_passes[index])) for index in pareto_front)
    for j in range(tot_reps):
        print(pareto_front)
        for i in sorted(pareto_front, reverse=True):
            del Xs[i]
            del Ys[i]
            del l_passes[i]
        pareto_front = obtain_pareto_front(Xs,Ys)
        for index in pareto_front:
            pf_passes.add(tuple(copy.deepcopy(l_passes[index])))
    with open(f"./results{extra_path}/l_passes_pareto.out","w") as f:
        for val in pf_passes:
            f.write(f"{val}\n")


    res = [list(x) for x in zip(*sorted(zip(pf_X, pf_Y),
                                         key = itemgetter(0)))]
    plt.style.use('bmh')
    plt.rcParams['axes.facecolor'] = 'white'
    plt.rcParams['savefig.facecolor'] = 'white'
    plt.grid(True)
    print(res)
    plt.plot(res[0], res[1],"o-", label="Pareto Front")
    x_st_line_O3 = [res[0][0], res[0][-1]]
    y_st_line_O3 = [0.8327, 0.8327]
    x_st_line_GA = [res[0][0], res[0][-1]]
    y_st_line_GA = [0.788, 0.788]
    plt.plot(x_st_line_O3, y_st_line_O3,"r-", label="-O3 t(s)")
    plt.plot(x_st_line_GA, y_st_line_GA,"g-", label="GA t(s)")
    # x_passes = [25,50,100,150,200]
    # l_t_passes = [0.831, 0.823, 0.819, 0.779, 0.781]
    x_passes = [50,200]
    l_t_passes = [0.823, 0.781]
    i = 0
    for val in l_t_passes:
        plt.plot(x_st_line_GA, [val,val],"-")
        plt.text(x_st_line_GA[1], val-0.015, f"{x_passes[i]} passes", verticalalignment='bottom', horizontalalignment='right')
        i+=1
    # plt.plot(x_passes, l_t_passes,"ko",label="GA")

    # plt.grid()
    plt.legend()
    plt.xlabel("Passes")
    plt.ylabel("t(s)")
    plt.savefig("./results{}/pareto_{}.png".format(extra_path,iter),dpi=300)
    plt.cla()
    plt.clf()

def main_thing(base_path: str = "", tot_reps : int = 2, base_path2 : str = ""):
    objectives_1 = []
    objectives_2 = []
    l_passes = []

    # if base_path2 == "":
    #     base_path2 = base_path
    for i in range(1,100):
        f_name = f"./output{base_path}/solutions_100_100{base_path2}_{i}.data"
        print(f_name)
        if os.path.exists(f_name):
            with open(f_name, "r") as f:
                for l in f.readlines()[1:]:
                    splitted_line = l.replace("\n","").split(" ")
                    # if "[" in l:
                    # print(float(splitted_line[2]))
                    if float(splitted_line[2]) <= 5000:
                        objectives_2.append(float(splitted_line[2]))
                        objectives_1.append(int(splitted_line[4]))

                        # print()
                        _pass = eval(" ".join(splitted_line[5:]).split("]")[0]+"]")
                        l_passes.append(_pass)    
        # print(objectives_1)
        # print(objectives_2)
    # print(objectives_1)
    plot_pareto_frontier(objectives_1,objectives_2,l_passes, "full_solutions",base_path, tot_reps)

if __name__ == "__main__":
    # main_thing()

    l_dir = ["_1Pass_PBC", "_5Pass_PBC", "_5Pass_SBX"]
    for dir_ in l_dir:
        main_thing(dir_, 4)
    # main_thing("_1Pass_PBC", 4)    
    # main_thing("_crossB_simple", 4, "_simple")    
    # main_thing("_crossB_bloque", 3, "_bloque")    