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
        confi_cluster = "1"
        confi_passes = 0
        config_file_passes = "passes_GA.out"
    else:
        config_jobid = str(sys.argv[1])
        confi_cluster = str(sys.argv[2])
        confi_passes = int(sys.argv[3])
        # config_file_passes = str(sys.argv[4])
    config_runs = 750
    last_n_save = 5

    total_bench = 11

    # for i in range(1,2):

    # Compile all the benchmarks into one 
    bench_route = "./cluster/" + confi_cluster
    list_benchmarks_with_route = [x for x in listdir(bench_route) if x != "bc" and x != "binaries" and x != "benchmarks_all"]
    bc_directory = "./cluster/"+ confi_cluster + "/bc/benchmarks_all/all.bc"
    # create_file_all_c_bc(route_bench=bench_route, list_benchmarks_with_route= list_benchmarks_with_route)

    l_passes = []
    # with open(config_file_passes, "r") as f:
    #     for linea in f:
    #         # Eliminar los corchetes y los espacios en blanco alrededor
    #         linea = linea.strip()[1:-1]
    #         # Convertir la cadena de elementos separados por comas a una lista de enteros
    #         vector = [int(x) for x in linea.split(',')]
    #         # Agregar el vector a la lista de vectores
    #         l_passes.append(vector)

    print(f"output_pareto_MO_CELL/passes_pareto.out")

    l_passes = []
    with open("output_pareto_MO_CELL/passes_pareto.out") as file:
        for line in file:
            if len(line.replace("\n","")) > 2:
                l_passes.append(eval(line.replace("\n","")))


    # Imprime el array obtenido
    print("Best solution array:", l_passes[confi_passes])


    for j in range(4):
        index_pass = confi_passes*4+j
        config_jobid = str(index_pass)
        print("Best solution array:", l_passes[index_pass])
        
        llvm = LlvmUtils(jobid=config_jobid,runs=config_runs, source = bc_directory)
        
        f_output = f"./output_pareto_MO_CELL/m_{config_jobid}.data"
        print(index_pass)
        passes = ""
        for i in range(len(l_passes[index_pass])): # Crear secuencia de pases
            passes += " {}".format(LlvmUtils.get_passes()[l_passes[index_pass][i]])

        with open(f_output,"w") as f:
            f.write(f"{l_passes[index_pass]}\n")
        llvm.link_solution(passes)
        llvm.get_runtime(True,f_output,last_n_save,False)

    # llvm = LlvmUtils(jobid=config_jobid,runs=config_runs, source = bc_directory)
    
    # print(confi_passes)
    # passes = ""
    # for i in range(len(l_passes[confi_passes])): # Crear secuencia de pases
    #     passes += " {}".format(LlvmUtils.get_passes()[l_passes[confi_passes][i]])

    # with open(f_output,"w") as f:
    #     f.write(f"{l_passes[confi_passes]}\n")
    # llvm.link_solution(passes)
    # llvm.get_runtime(True,f_output,last_n_save,False)

