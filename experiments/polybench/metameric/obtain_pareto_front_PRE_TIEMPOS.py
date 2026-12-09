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

def plot_pareto_frontier(Xs, Ys, l_passes, iter, l_dir):
    print("Hacemos plot")

    pareto_front = obtain_pareto_front(Xs,Ys)
    print(pareto_front)
    pf_X = [Xs[index] for index in pareto_front]
    pf_Y = [Ys[index] for index in pareto_front]
    pf_passes = set(tuple(copy.deepcopy(l_passes[index])) for index in pareto_front)
    for j in range(3):
        for i in sorted(pareto_front, reverse=True):
            del Xs[i]
            del Ys[i]
            del l_passes[i]
        pareto_front = obtain_pareto_front(Xs,Ys)
        for index in pareto_front:
            pf_passes.add(tuple(copy.deepcopy(l_passes[index])))
    with open(f"./{l_dir}/l_passes.out","w") as f:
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
    plt.savefig("./{}/pareto_{}.png".format(l_dir, iter),dpi=300)
    plt.cla()
    plt.clf()

if __name__ == "__main__":

    # for i in range(30):
    #     f_name = "solutions_200_200_{}.data".format(i)
    #     if os.path.exists(f_name):
    #         objectives_1 = []
    #         objectives_2 = []

    #         with open(f_name, "r") as f:
    #             for l in f.readlines():
    #                 if "[" in l:
    #                     if float(l.split(" ")[3]) <= 5000:
    #                         objectives_1.append(int(l.split(" ")[2]))
    #                         objectives_2.append(float(l.split(" ")[3]))
            
    #         # print(objectives_1)
    #         # print(objectives_2)
    #         plot_pareto_frontier(objectives_1,objectives_2, i)

    l_dir = "./output_MGA_Poly/"
    objectives_1 = []
    objectives_2 = []
    l_passes = []
    for i in range(1,31):
        f_name = f"./{l_dir}/solutions_100_100_{i}.data"
        if os.path.exists(f_name):
            print(f_name)
            with open(f_name, "r") as f:
                for l in f.readlines()[1:]:
                    splitted_line = l.replace("\n","").split(" ")
                    # if "[" in l:
                    # print(float(splitted_line[2]))
                    if float(splitted_line[2]) <= 5000:
                        objectives_2.append(float(splitted_line[2]))
                        objectives_1.append(int(splitted_line[3]))

                        _pass = eval(" ".join(splitted_line[5:]))
                        l_passes.append(_pass)    
        # print(objectives_1)
        # print(objectives_2)
    # print(objectives_1)
    plot_pareto_frontier(objectives_1,objectives_2,l_passes, "full_solutions", l_dir)