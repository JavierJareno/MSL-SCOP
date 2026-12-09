import re
import warnings
with warnings.catch_warnings():
	warnings.simplefilter('ignore', SyntaxWarning)
from os import listdir
from create_file_all_c_bc import create_file_all_c_bc
import os
from subprocess import DEVNULL, STDOUT, check_call
import time
import sys
# from multiprocess import set_start_method, freeze_support
from LlvmUtilsV4 import LlvmUtils

# def medir_tiempo(n_runs : int, exec_file : str):
#     act_dir = os.getcwd()
#     os.chdir(exec_file.rsplit("/",1)[0])
#     n_file = exec_file.rsplit("/",1)[1]

#     print(n_file)
#     elapsed_time = []
#     for _ in range(n_runs):
#         start_time = time.time()
#         check_call(n_file, stdout=DEVNULL, stderr=STDOUT)
#         end_time = time.time()
#         elapsed_time.append(end_time-start_time)

#     os.chdir(act_dir)


if __name__ == '__main__':
    if len(sys.argv) == 1:
        config_jobid = "1"
        # confi_cluster = "1"
        # confi_passes = 0
        # config_file_passes = "passes_GA.out"
    else:
        config_jobid = str(sys.argv[1])
        # confi_cluster = str(sys.argv[2])
        # confi_passes = int(sys.argv[2])
        # config_file_passes = str(sys.argv[4])
    config_runs = 1500
    last_n_save = 5

    total_bench = 11

    # for i in range(1,2):

    # Compile all the benchmarks into one 
    # bench_route = "./cluster/" + confi_cluster
    # list_benchmarks_with_route = [x for x in listdir(bench_route) if x != "bc" and x != "binaries" and x != "benchmarks_all"]
    # bc_directory = "./cluster/"+ confi_cluster + "/bc/benchmarks_all/all.bc"
    # create_file_all_c_bc(route_bench=bench_route, list_benchmarks_with_route= list_benchmarks_with_route)
    bc_directory = "./polybench/polybench_small.bc"
    l_passes = []
    # with open(config_file_passes, "r") as f:
    #     for linea in f:
    #         # Eliminar los corchetes y los espacios en blanco alrededor
    #         linea = linea.strip()[1:-1]
    #         # Convertir la cadena de elementos separados por comas a una lista de enteros
    #         vector = [int(x) for x in linea.split(',')]
    #         # Agregar el vector a la lista de vectores
    #         l_passes.append(vector)


    # Lee el archivo y busca la línea "Best solution"
    l_nums = [10, 25, 50, 100, 150, 200, 300]
    len_sol = int(config_jobid.split("_")[0])
    index = int(config_jobid.split("_")[1])
    # for i in range(len(l_nums)):
    #     if len_sol == l_nums[i]:
    #         index = i 
    # aux = int(config_jobid.split("_")[1])+1
    # print(f"results_source/results_{len_sol}_50_50_{index}_{aux}.data")
    best_val = 22222
    best_solution = []
    with open(f"./results_GA_Passes/{len_sol}.data", "r") as file:
        line = file.readlines()[index]
            # line = line.replace("\n","")
            # print(line.split("]")[1][1:])
            # val = float(line.split("]")[1][1:])
            # if val < best_val:
        print(line)
        best_val = float(line.split("]")[1][1:])
        best_solution = eval(line.split("]")[0]+"]")


    # Imprime el array obtenido
    print("Best solution array:", best_solution)


    llvm = LlvmUtils(jobid=config_jobid,runs=config_runs, source = bc_directory)
    
    # n_passes = [25,50,100,150,200]
    f_output = f"./output_passes/m_{config_jobid}.data"
    # print(confi_passes)
    passes = ""
    for i in range(len(best_solution)): # Crear secuencia de pases
        passes += " {}".format(LlvmUtils.get_passes()[best_solution[i]])

    llvm.link_solution(passes)
    llvm.get_runtime(True,f_output,last_n_save)

