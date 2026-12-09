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
    
    config_jobid = str(sys.argv[1])
    # confi_cluster = str(sys.argv[2])
    confi_passes = int(sys.argv[1])
    # config_tipo = str(sys.argv[4])
        # config_file_passes = str(sys.argv[4])
    config_runs = 1000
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

    # print(f"output_pareto_gramatica/passes_pareto.out")

    l_passes = []

    i = 0
    l_passes_ref = []
    with open("l_passes.out","r") as f:
        for l in f.readlines():
            l_passes_ref.append(eval(l.replace("\n","")))
            # if i == config_id_pass:
            # i+= 1
    with open(f"output_pareto_reduce_start_1/l_passes_pareto.out") as file:
        for line in file.readlines():
            if len(line.replace("\n","")) > 2:
                _pass = eval(line.replace("\n",""))[0]
                _l_index = eval(line.replace("\n",""))[1]
                # print(_l_index)
                # print(l_passes_ref[i])
                l_final = [l_passes_ref[_l_index][i] for i,val in enumerate(_pass) if val == 1]
                # print(l_final)
                l_passes.append(l_final)

    # Imprime el array obtenido
    for j in range(4):
        index_pass = confi_passes*4+j
        # print(len(l_passes),index_pass)
        config_jobid = str(index_pass)
        print(len(l_passes))
        print("Best solution array:", l_passes[index_pass])
        f_output = f"./output_pareto_reduce_start_1/m_{config_jobid}.data"
        
        llvm = LlvmUtils(jobid=config_jobid,runs=config_runs, source = bc_directory)
        
        print(index_pass)
        passes = ""
        for i in range(len(l_passes[index_pass])): # Crear secuencia de pases
            passes += " {}".format(LlvmUtils.get_passes()[l_passes[index_pass][i]])

        with open(f_output,"w") as f:
            f.write(f"{len(l_passes[index_pass])}\n")
        llvm.link_solution(passes)
        llvm.get_runtime(True,f_output,last_n_save,False)

