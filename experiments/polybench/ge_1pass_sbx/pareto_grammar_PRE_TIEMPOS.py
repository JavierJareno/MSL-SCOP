import matplotlib.pyplot as plt
from operator import itemgetter
import os

import copy
def obtain_pareto_front(X, Y):
    pareto_front = []
    i = 0

    # Lista de índices en el frente de Pareto
    pareto_indices = []
    
    # Iterar sobre cada combinación de puntos
    for i in range(len(X)):
        dominated = False
        for j in range(len(X)):
            # Comprobar si el punto j domina al punto i
            if (X[j] < X[i] and Y[j] <= Y[i]) or (Y[j] < Y[i] and X[j] <= X[i]):
                dominated = True
                break
        if not dominated:
            pareto_indices.append(i)
    
    return pareto_indices

def plot_pareto_frontier(Xs, Ys, l_passes, iter, extra_path : str, tot_reps : int = 2):
    print("Hacemos plot")

    pareto_front = obtain_pareto_front(Xs,Ys)
    pf_X = [Xs[index] for index in pareto_front]
    pf_Y = [Ys[index] for index in pareto_front]
    pf_passes = set(tuple(copy.deepcopy(l_passes[index])) for index in pareto_front)
    plt.style.use('bmh')
    plt.rcParams['axes.facecolor'] = 'white'
    plt.rcParams['savefig.facecolor'] = 'white'
    res = [list(x) for x in zip(*sorted(zip(pf_X, pf_Y),
                                         key = itemgetter(0)))]
    plt.grid(True)
    print(res)
    plt.plot(res[0], res[1],"o-", label="Pareto Front")
    
    for j in range(tot_reps):
        print(pareto_front)
        for i in sorted(pareto_front, reverse=True):
            del Xs[i]
            del Ys[i]
            del l_passes[i]
        pareto_front = obtain_pareto_front(Xs,Ys)
        for index in pareto_front:
            pf_passes.add(tuple(copy.deepcopy(l_passes[index])))
        pf_X_aux = [Xs[index] for index in pareto_front]
        pf_Y_aux = [Ys[index] for index in pareto_front]
        res_aux = [list(x) for x in zip(*sorted(zip(pf_X_aux, pf_Y_aux),
                                         key = itemgetter(0)))]
        plt.plot(res_aux[0], res_aux[1],"o-", label="Pareto Front")
    with open(f"./results{extra_path}/l_passes_pareto.out","w") as f:
        for val in pf_passes:
            f.write(f"{val}\n")


    x_st_line_O3 = [res[0][0], res[0][-1]]
    y_st_line_O3 = [0.206, 0.206]
    x_st_line_O0 = [res[0][0], res[0][-1]]
    y_st_line_O0 = [0.303, 0.303]
    plt.plot(x_st_line_O3, y_st_line_O3,"r-", label="-O3 t(s)")
    plt.plot(x_st_line_O0, y_st_line_O0,"g-", label="-O0 t(s)")
    # x_passes = [25,50,100,150,200]
    # l_t_passes = [0.831, 0.823, 0.819, 0.779, 0.781]
    x_passes = [25, 50, 300]
    l_t_passes = [0.14 ,0.13, 0.11]
    i = 0
    for val in l_t_passes:
        plt.plot(x_st_line_O0, [val,val],"-")
        plt.text(x_st_line_O0[1], val, f"{x_passes[i]} passes", verticalalignment='bottom', horizontalalignment='right')
        i+=1
    # plt.plot(x_passes, l_t_passes,"ko",label="GA")

    # plt.grid()
    plt.legend()
    plt.xlabel("Passes")
    plt.ylabel("t(s)")
    plt.savefig("./results{}/pareto_PRE_{}.png".format(extra_path,iter),dpi=300)
    plt.cla()
    plt.clf()

def main_thing(base_path: str = "", tot_reps : int = 2, base_path2 : str = ""):
    objectives_1 = []
    objectives_2 = []
    l_passes = []

    if base_path2 == "":
        base_path2 = base_path
    for archivo in os.listdir(f"./output{base_path}"):
        # Verifica si "solutions" está en el nombre del archivo
        if "solutions" in archivo:
            f_name = f"./output{base_path}/{archivo}"
            print(f_name)
            if os.path.exists(f_name):
                with open(f_name, "r") as f:
                    for l in f.readlines()[1:]:
                        splitted_line = l.replace("\n","").split(" ")
                        # if "[" in l:
                        # print(float(splitted_line[2]))
                        # print(splitted_line)
                        if float(splitted_line[2]) <= 5000:
                            # print(float(splitted_line[2]))
                            objectives_2.append(float(splitted_line[2]))
                            objectives_1.append(int(splitted_line[4]))

                            # print()
                            _pass = eval(" ".join(splitted_line[5:]).split("]")[0]+"]")
                            l_passes.append(_pass)  
    plot_pareto_frontier(objectives_1,objectives_2,l_passes, "full_solutions_PRE",base_path, tot_reps)

if __name__ == "__main__":
    # main_thing()
    # main_thing("_simple", 4)    
    # main_thing("_crossB_simple", 4, "_simple")    
    main_thing("_grammar_simple", 8, "_grammar_simple")    