import warnings
with warnings.catch_warnings():
	warnings.simplefilter('ignore', SyntaxWarning)
from os import listdir
from create_file_all_c_bc import create_file_all_c_bc
from jmetal.algorithm.singleobjective import GeneticAlgorithm
import sys
from jmetal.operator.mutation import IntegerPolynomialMutation, SimpleRandomMutationInteger
from jmetal.operator.selection import BinaryTournamentSelection, RouletteWheelSelection,BestSolutionSelection
from jmetal.operator.crossover import IntegerTwoPointBlockCrossover
from jmetal.util.termination_criterion import StoppingByEvaluations
import os
from optimizationLLVMproblem import optimizationLLVMproblem
import random
# from multiprocess import set_start_method, freeze_support
if __name__ == '__main__':

    # set_start_method("fork",force=True)
    # SEMILLA
    random.seed(int(sys.argv[2]))

    ### SETTINGS
    # config_max_evaluations = 5000
    config_max_evaluations = 10000
    # config_population_size = 50
    config_population_size = 50
    # config_offspring_population_size = 50
    config_offspring_population_size = config_population_size
    config_probability_mutation = 0.075
    config_probability_crossover = 0.99
    config_assambly_lines = False # True means fitness = code lines, False means fitness = runtime
    config_dictionary_preloaded = False # True for load an initial dictionary

    config_min_passes = 10
    config_max_passes = 100

    config_dictionary_name = 'dictionarys/llvm_dict_runtimes.data'
    config_verbose = True
    config_jobid = str(sys.argv[1])
    config_runs = 3

    confi_cluster = "1"

    file_gramatica = "gramatica_simple.txt"
    config_val_wrap = 1
    config_max_codon = 100

    config_block_size = 2
    config_n_blocks = 25
    config_solution_length = config_block_size * config_n_blocks

    config_output_folder = "output_crossB_simple"
    name = "_gramatica"

    total_bench = 11
    # for i in range(1,2):

    # Compile all the benchmarks into one 
    bench_route = "./clustered_benchmarks/clustering_benchmarks/" + confi_cluster
    list_benchmarks_with_route = [x for x in listdir(bench_route) if x != "bc" and x != "binaries" and x != "benchmarks_all"]
    bc_directory = "clustered_benchmarks/clustering_benchmarks/" + confi_cluster + f"/bc/benchmarks_all/all.bc"
    # create_file_all_c_bc(route_bench=bench_route, list_benchmarks_with_route= list_benchmarks_with_route, jobid=config_jobid)
    
    if os.path.exists("probabilities_{}.data".format(config_jobid)):
        os.remove("probabilities_{}.data".format(config_jobid))

    # Problem set
    problem = optimizationLLVMproblem(max_evaluations=config_max_evaluations,
                                population_size=config_population_size,
                                offspring_population_size=config_offspring_population_size,
                                solution_length=config_solution_length,
                                dictionary_preloaded=config_dictionary_preloaded,
                                dictionary_name=config_dictionary_name,
                                assambly_lines=config_assambly_lines,
                                verbose=config_verbose,
                                jobid=config_jobid,
                                upper_bound=config_max_codon,
                                bc_directory=bc_directory,
                                val_wrap=config_val_wrap,
                                file_gramatica=file_gramatica,
                                min_passes=config_min_passes,
                                max_passes=config_max_passes,
                                runs=config_runs,
                                output_folder=config_output_folder)

    # Algorithm set
    algorithm = GeneticAlgorithm(
        problem=problem,
        population_size=config_population_size,
        offspring_population_size=config_offspring_population_size,
        mutation=IntegerPolynomialMutation(config_probability_mutation),
        crossover=IntegerTwoPointBlockCrossover(config_probability_crossover, config_block_size),
        selection=BinaryTournamentSelection(),
        termination_criterion=StoppingByEvaluations(max_evaluations=config_max_evaluations),
        jobid = config_jobid
    )

    algorithm.run()

    with open("./{}/results_{}.data".format(config_output_folder,config_jobid+ name),"w") as file:
        #Outputs
        file.write('\nSettings:')
        file.write(f'\n\tAlgorithm: {algorithm.get_name()}')
        file.write(f'\n\tProblem: {problem.name()}')
        file.write(f'\n\tComputing time: {algorithm.total_computing_time} seconds')
        file.write(f'\n\tMax evaluations: {config_max_evaluations}')
        file.write(f'\n\tPopulation size: {config_population_size}')
        file.write(f'\n\tVal_Wrap size: {config_val_wrap}')
        file.write(f'\n\tOffspring population size: {config_offspring_population_size}')
        file.write(f'\n\tProbability mutation: {config_probability_mutation}')
        file.write(f'\n\tProbability crossover: {config_probability_crossover}')
        file.write(f'\n\tSolution length: {config_solution_length}')
        file.write(f'\n\tOpt executed one by one: {problem.get_onebyone()} times')
        file.write('\nResults:')
        file.write(f'\n\tBest solution: {algorithm.get_result().variables}')
        file.write(f'\n\tFitness: {algorithm.get_result().objectives[0]}')

    print('\nSettings:')
    print(f'\tAlgorithm: {algorithm.get_name()}')
    print(f'\tProblem: {problem.name()}')
    print(f'\tComputing time: {algorithm.total_computing_time} seconds')
    print(f'\tMax evaluations: {config_max_evaluations}')
    print(f'\tPopulation size: {config_population_size}')
    print(f'\tOffspring population size: {config_offspring_population_size}')
    print(f'\tProbability mutation: {config_probability_mutation}')
    print(f'\tProbability crossover: {config_probability_crossover}')
    print(f'\tSolution length: {config_solution_length}')
    print(f'\tOpt executed one by one: {problem.get_onebyone()} times')
    print('\nResults:')
    print(f'\tBest solution: {algorithm.get_result().variables}')
    print(f'\tFitness: {algorithm.get_result().objectives[0]}')
