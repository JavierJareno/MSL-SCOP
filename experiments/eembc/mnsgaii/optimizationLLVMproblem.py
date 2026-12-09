import sys
from jmetal.core.problem import IntegerProblem
from jmetal.core.solution import IntegerSolution
from gramatica import Gramatica, crear_gramatica
# from   LlvmUtilsV4 import LlvmUtils
from LlvmUtilsV4 import LlvmUtils
import random


class optimizationLLVMproblem(IntegerProblem):

    def __init__(self,  is_minimization: bool = True, max_evaluations: int = 25000,
                 from_file: bool = False, filename: str = None, solution_length: int = 300,
                 population_size : int = 30, offspring_population_size = int, verbose: bool = True,
                 upper_bound : int = 87, assambly_lines: bool = True, jobid: str = "0",
                 dictionary_preloaded: bool = False, dictionary_name: str = 'dictionarys/llvm_dict_runtimes.data',
                 bc_directory : str = "clustered_benchmarks/clustering_benchmarks/1/bc/benchmarks_all/all.bc", runs : int = 3,
                 upper_bound_variables : int = 100, lower_bound_variables : int = 30 ):
        # Gramatica empleada
        # self.gramatica : Gramatica = crear_gramatica(file_gramatica)
        # self.val_wrap = val_wrap
        # ID del trabajo
        self.jobid = jobid
        # Utilidades LLVM
        self.llvm = LlvmUtils(jobid=self.jobid,runs=runs, source = bc_directory)

        # Número de genomas por individuo
        self.n_of_variables = solution_length

        # Rango de nº de variables
        self.upper_bound_variables = upper_bound_variables
        self.lower_bound_variables = lower_bound_variables

        # Rango de valores 
        self.lower_bound = 0
        self.upper_bound = upper_bound

        self.obj_directions = [self.MINIMIZE if is_minimization else self.MAXIMIZE]

        # Objetivos
        self.n_of_objectives = 2
        self.n_of_constraints = 0
        self.is_minimization = is_minimization

        self.obj_directions = [self.MAXIMIZE, self.MINIMIZE]
        self.obj_labels = ["t(s)", "No. of Passes"]

        # Configuracion evaluations
        self.max_evaluations = max_evaluations
        self.evaluations = 0
        self.epoch = 1
        print('epoch {}'.format(self.epoch))


        self.phenotype = 0

        # Tamaño de la poblacion
        self.population_size = population_size

        # Numero de descendientes
        self.offspring_population_size = offspring_population_size

        # Cambiar heuristica
        self.assambly_lines = assambly_lines # False means fitness = runtime. True means fitness = code lines

        self.file_name_data = f"./output/solutions_{self.population_size}_{self.offspring_population_size}_{self.jobid}.data"


        self.dictionary = dict()
        self.verbose = verbose


        if dictionary_preloaded:
            LlvmUtils.fileToDictionary(dictionary_name,self.dictionary)

    def name(self):
        return 'Optimization LLVM Problem'

    def create_solution(self) -> IntegerSolution:
        n_variables = random.randint(self.lower_bound_variables, self.upper_bound_variables)
        new_solution = IntegerSolution(
            [self.lower_bound for x in range(n_variables)], [self.upper_bound for x in range(n_variables)], self.number_of_objectives(), self.number_of_constraints()
        )
        new_solution.variables = [
            round(random.uniform(self.lower_bound * 1.0, self.upper_bound * 1.0))
            for i in range(n_variables)
        ]

        return new_solution

    def number_of_variables(self) -> int:
        return self.n_of_variables

    def number_of_objectives(self) -> int:
        return self.n_of_objectives

    def number_of_constraints(self) -> int:
        return self.n_of_constraints

    # def get_passes_solution(self, solution) -> str:
    #     expr = self.gramatica.crear_expresion(solution,self.val_wrap)
    #     if expr:
    #         return Gramatica.imprimir_expresion(expr), expr
    #     else:
    #         print("Supera valor wrap")
    #         return None, expr

    def evaluate(self, solution: IntegerSolution) -> IntegerSolution:
        # solution: IntegerSolution = tupla_orig[0] 
        # jobid : str = tupla_orig[1]
        # compiled : bool = tupla_orig[2]
        # Para controlar qué individuo estamos evaluando
        passes = ""
        for i in range(len(solution.variables)): # Crear secuencia de pases
            passes += " {}".format(LlvmUtils.get_passes()[solution.variables[i]])

        key = "{}".format(solution.variables)       # Secuencia de passes
        value = self.dictionary.get(key)            # Comprobar si ya se habia medido la secuencia de pases
        if len(solution.variables) > self.upper_bound_variables or len(solution.variables) < self.lower_bound_variables:
             solution.objectives[0] = sys.maxsize
             t_elapsed_compilation = 0
        elif value == None: # When the key is not in dictionary
            compiled, t_elapsed_compilation = self.llvm.link_solution(passes)
            solution.objectives[0] = self.llvm.get_runtime(compiled)
            self.dictionary.update({key: solution.objectives[0]})       # Se añade al diccionario
        else: # When the key is in dictionary
            solution.objectives[0] = value
            t_elapsed_compilation = 0

        self.phenotype +=1

        # Limite de individuos
        limit = [self.offspring_population_size if self.epoch != 1 else self.population_size]
        if self.phenotype%(limit[0]+1) == 0: # Si ha llegado al limite
            self.epoch += 1     # Siguiente epoch
            self.phenotype = 1  # Empieza 0 en fenotipo
            print("epoch {}".format(self.epoch))    # Nueva epoch
        # print("Limite " + str(limit) + " phen = " + str(self.phenotype))
        
        
        solution.objectives[1] = len(solution.variables)

        if solution.objectives[0] > 10:
            solution.objectives[1] = sys.maxsize
        if self.verbose:
            #print("evaluated solution {:3} from epoch {:3} : variables = {}, fitness = {:>7}"\
            #       .format(self.phenotype,self.epoch,solution.variables,solution.objectives[0]))
            if self.phenotype == 1 and self.epoch == 1 :
                with open(self.file_name_data,"w") as file:
                    file.write("{} {} {} {} {}\n".format("epoch","iter","fitness","len_solution" ,"t_compilation", "variables",))
            with open(self.file_name_data,"a") as file:
                file.write("{:03} {:03} {:.10f} {:03} {} {}\n"\
                   .format(self.epoch,self.phenotype,solution.objectives[0], solution.objectives[1],t_elapsed_compilation,solution.variables))
        return solution

    def get_onebyone(self):
        return self.llvm.get_onebyone()

    ### FOR TERMINATION CRITERION ###
    def update(self, *args, **kwargs):
        self.evaluations = kwargs['EVALUATIONS']

    def get_name(self):
        return "optimizationLLVMproblem"
    ### FOR TERMINATION CRITERION ###
    @property
    def is_met(self):
        met = self.evaluations >= self.max_evaluations
        if self.phenotype*self.epoch % 1 == 0 or met:
            if met:
                filename = "new_dictionary_{}_{}_{}_{}.data".format(self.population_size,
                            self.offspring_population_size, self.phenotype*self.epoch,
                            self.jobid)
            elif self.phenotype*self.epoch % 1 == 0:
                filename = "tmp_solutions_{}_{}_{}_{}.data".format(self.population_size,
                            self.offspring_population_size, self.phenotype*self.epoch,
                            self.jobid)
            LlvmUtils.dictionaryToFile(filename,self.dictionary)
        return met
