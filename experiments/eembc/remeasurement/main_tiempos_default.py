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
        config_opt = 0
    else:
        config_jobid = str(sys.argv[1])
        confi_cluster = str(sys.argv[2])
        config_opt = int(sys.argv[3])
    config_runs = 100
    last_n_save = 2

    total_bench = 11

    # for i in range(1,2):

    # Compile all the benchmarks into one 
    bench_route = "./cluster/" + confi_cluster
    list_benchmarks_with_route = [x for x in listdir(bench_route) if x != "bc" and x != "binaries" and x != "benchmarks_all"]
    bc_directory = "./cluster/"+ confi_cluster + "/bc/benchmarks_all/all.bc"
    # create_file_all_c_bc(route_bench=bench_route, list_benchmarks_with_route= list_benchmarks_with_route)

    llvm = LlvmUtils(jobid=config_jobid,runs=config_runs, source = bc_directory)

    l_passses = ["-O0", "-O1", "-O2", "-O3", "-Os", "-Oz"]
    n_passes = ["_O0", "_O1", "_O2", "_O3", "_Os", "_Oz"]
    f_output = f"./output/measures{n_passes[config_opt]}_{config_jobid}.data"

    llvm.link_solution(l_passses[config_opt])
    llvm.get_runtime(True,f_output,last_n_save)


    # cur_dir = os.getcwd()