import warnings
with warnings.catch_warnings():
	warnings.simplefilter('ignore', SyntaxWarning)
from os import listdir
from create_file_all_c_bc import create_file_all_c_bc
from jmetal.algorithm.singleobjective import GeneticAlgorithm

from jmetal.operator.mutation import IntegerPolynomialMutation
from jmetal.operator.selection import BinaryTournamentSelection, RouletteWheelSelection
from jmetal.operator.crossover import IntegerSBXCrossover
from jmetal.util.termination_criterion import StoppingByEvaluations
import os
from reduceLLVMproblem import reduceLLVMproblem
import random
import sys
# from multiprocess import set_start_method, freeze_support
if __name__ == '__main__':
    # set_start_method("fork",force=True)
    # SEMILLA
    random.seed(int(sys.argv[2]))

    ### SETTINGS
    # config_max_evaluations = 5000
    config_max_evaluations = 20000
    # config_population_size = 50
    config_population_size = 50
    # config_offspring_population_size = 50
    config_offspring_population_size = config_population_size
    config_probability_crossover = 0.97
    # config_solution_length = int(sys.argv[3])
    config_probability_mutation = 0.1
    config_assambly_lines = False # True means fitness = code lines, False means fitness = runtime
    config_dictionary_preloaded = False # True for load an initial dictionary

    config_id_pass = int(sys.argv[3])

    config_dictionary_name = 'dictionarys/llvm_dict_runtimes.data'
    config_verbose = True
    config_jobid = f"reduce_{str(sys.argv[1])}"
    # confi_cluster = str(sys.argv[2])
    config_runs = 5

    config_output_path = "./output_GA_reduce_size_300"
    total_bench = 11

    i = 0
    print(config_id_pass)
    with open("l_passes.out","r") as f:
        for l in f.readlines():
            if i == config_id_pass:
                pass_seq = eval(l.replace("\n",""))
            i+= 1
    # for i in range(1,2):

    # Compile all the benchmarks into one 
    # bench_route = "./clustered_benchmarks/clustering_benchmarks/" + confi_cluster
    # list_benchmarks_with_route = [x for x in listdir(bench_route) if x != "bc" and x != "binaries" and x != "benchmarks_all"]
    bc_directory = "./polybench/polybench_small.bc"
    # create_file_all_c_bc(route_bench=bench_route, list_benchmarks_with_route= list_benchmarks_with_route, jobid=config_jobid)
    
    if os.path.exists("probabilities_{}.data".format(config_jobid)):
        os.remove("probabilities_{}.data".format(config_jobid))

    # Problem set
    problem = reduceLLVMproblem(max_evaluations=config_max_evaluations,
                                population_size=config_population_size,
                                offspring_population_size=config_offspring_population_size,
                                # solution_length=config_solution_length,
                                dictionary_preloaded=config_dictionary_preloaded,
                                dictionary_name=config_dictionary_name,
                                assambly_lines=config_assambly_lines,
                                verbose=config_verbose,
                                jobid=config_jobid,
                                bc_directory=bc_directory,
                                runs=config_runs,
                                output_path = config_output_path,
                                pass_seq = pass_seq)

    # Algorithm set
    algorithm = GeneticAlgorithm(
        problem=problem,
        population_size=config_population_size,
        offspring_population_size=config_offspring_population_size,
        mutation=IntegerPolynomialMutation(config_probability_mutation),
        crossover=IntegerSBXCrossover(config_probability_crossover),
        selection=BinaryTournamentSelection(),
        termination_criterion=StoppingByEvaluations(max_evaluations=config_max_evaluations),
        jobid = config_jobid
    )

    algorithm.run()

    with open(f"{config_output_path}/results_{config_population_size}_{config_offspring_population_size}_{config_jobid}.data","w") as file:
        #Outputs
        file.write('\nSettings:')
        file.write(f'\n\tAlgorithm: {algorithm.get_name()}')
        file.write(f'\n\tProblem: {problem.get_name()}')
        file.write(f'\n\tComputing time: {algorithm.total_computing_time} seconds')
        file.write(f'\n\tMax evaluations: {config_max_evaluations}')
        file.write(f'\n\tPopulation size: {config_population_size}')
        file.write(f'\n\tOffspring population size: {config_offspring_population_size}')
        file.write(f'\n\tProbability mutation: {config_probability_mutation}')
        file.write(f'\n\tProbability crossover: {config_probability_crossover}')
        # file.write(f'\n\tSolution length: {config_solution_length}')
        file.write(f'\n\tOpt executed one by one: {problem.get_onebyone()} times')
        file.write('\nResults:')
        file.write(f'\n\tBest solution: {algorithm.get_result().variables}')
        file.write(f'\n\tFitness: {algorithm.get_result().objectives[0]}')

    print('\nSettings:')
    print(f'\tAlgorithm: {algorithm.get_name()}')
    print(f'\tProblem: {problem.get_name()}')
    print(f'\tComputing time: {algorithm.total_computing_time} seconds')
    print(f'\tMax evaluations: {config_max_evaluations}')
    print(f'\tPopulation size: {config_population_size}')
    print(f'\tOffspring population size: {config_offspring_population_size}')
    print(f'\tProbability mutation: {config_probability_mutation}')
    print(f'\tProbability crossover: {config_probability_crossover}')
    # print(f'\tSolution length: {config_solution_length}')
    print(f'\tOpt executed one by one: {problem.get_onebyone()} times')
    print('\nResults:')
    print(f'\tBest solution: {algorithm.get_result().variables}')
    print(f'\tFitness: {algorithm.get_result().objectives[0]}')
