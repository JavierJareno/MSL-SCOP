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
    config_runs = 1200
    last_n_save = 5

    total_bench = 11

    # for i in range(1,2):

    bc_directory = "./polybench/polybench_small.bc"
    l_passes = []


    l_dir = "./output_pareto_NSGA/"
    l_passes = []
    with open(f"{l_dir}/l_passes_pareto.out") as file:
        for line in file:
            if len(line.replace("\n","")) > 2:
                l_passes.append(eval(line.replace("\n","")))

    # Imprime el array obtenido
    for j in range(5):
        index_pass = confi_passes*5+j
        # print(len(l_passes),index_pass)
        config_jobid = str(index_pass)
        print("Best solution array:", l_passes[index_pass])
        f_output = f"{l_dir}/m_{config_jobid}.data"

        llvm = LlvmUtils(jobid=config_jobid,runs=config_runs, source = bc_directory)
        
        print(index_pass)
        passes = ""
        for i in range(len(l_passes[index_pass])): # Crear secuencia de pases
            passes += " {}".format(LlvmUtils.get_passes()[l_passes[index_pass][i]])

        with open(f_output,"w") as f:
            f.write(f"{len(l_passes[index_pass])}\n")
        llvm.link_solution(passes)
        llvm.get_runtime(True,f_output,last_n_save,False)
