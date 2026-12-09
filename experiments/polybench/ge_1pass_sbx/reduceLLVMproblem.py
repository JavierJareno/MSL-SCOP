import sys
from jmetal.core.problem import IntegerProblem
from jmetal.core.solution import IntegerSolution

# from   LlvmUtilsV4 import LlvmUtils
from LlvmUtilsV4 import LlvmUtils



class reduceLLVMproblem(IntegerProblem):

    def __init__(self, is_minimization: bool = True, max_evaluations: int = 25000,
                 from_file: bool = False, filename: str = None, solution_length: int = 300,
                 population_size : int = 30, offspring_population_size = int, verbose: bool = True,
                 upper_bound : int = 87, assambly_lines: bool = True, jobid: str = "0",
                 dictionary_preloaded: bool = False, dictionary_name: str = 'dictionarys/llvm_dict_runtimes.data',
                 bc_directory : str = "clustered_benchmarks/clustering_benchmarks/1/bc/benchmarks_all/all.bc", runs : int = 3,
                 output_path : str = "./output", pass_seq : list = []):

        # ID del trabajo
        self.jobid = jobid

        # Utilidades LLVM
        self.llvm = LlvmUtils(jobid=self.jobid,runs=runs, source = bc_directory)

        self.pass_original = pass_seq
        # Número de genomas por individuo
        self.n_of_variables = len(self.pass_original)

        # Rango de valores 
        self.lower_bound = [0 for _ in range(self.n_of_variables)]
        self.upper_bound = [1 for _ in range(self.n_of_variables)]

        self.obj_directions = [self.MINIMIZE if is_minimization else self.MAXIMIZE]

        # Objetivos
        self.n_of_objectives = 1
        self.n_of_constraints = 0
        self.is_minimization = is_minimization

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


        self.dictionary = dict()
        self.verbose = verbose

        self.file_name_data = f"{output_path}/solutions_{self.n_of_variables}_{self.population_size}_{self.offspring_population_size}_{self.jobid}.data"


        if dictionary_preloaded:
            LlvmUtils.fileToDictionary(dictionary_name,self.dictionary)

    def name(self):
        return 'Optimization LLVM Problem'

    def number_of_variables(self) -> int:
        return self.n_of_variables

    def number_of_objectives(self) -> int:
        return self.n_of_objectives

    def number_of_constraints(self) -> int:
        return self.n_of_constraints

    def evaluate(self, solution: IntegerSolution) -> IntegerSolution:
        passes = ""
        for i in range(len(solution.variables)): # Crear secuencia de pases
            if solution.variables[i]:
                passes += " {}".format(LlvmUtils.get_passes()[self.pass_original[i]])

        compiled, t_elapsed_compilation = self.llvm.link_solution(passes)
        # Para controlar qué individuo estamos evaluando
        self.phenotype +=1

        # Limite de individuos
        limit = [self.offspring_population_size if self.epoch != 1 else self.population_size]
        if self.phenotype%(limit[0]+1) == 0: # Si ha llegado al limite
            self.epoch += 1     # Siguiente epoch
            self.phenotype = 1  # Empieza 0 en fenotipo
            print("epoch {}".format(self.epoch))    # Nueva epoch
        # print("Limite " + str(limit) + " phen = " + str(self.phenotype))

        key = "{}".format(solution.variables)       # Secuencia de passes
        value = self.dictionary.get(key)            # Comprobar si ya se habia medido la secuencia de pases

        if value == None: # When the key is not in dictionary
            
            solution.objectives[0] = self.llvm.get_runtime(compiled)
            self.dictionary.update({key: solution.objectives[0]})       # Se añade al diccionario
            
        else: # When the key is in dictionary
            solution.objectives[0] = value
        if self.verbose:
            #print("evaluated solution {:3} from epoch {:3} : variables = {}, fitness = {:>7}"\
            #       .format(self.phenotype,self.epoch,solution.variables,solution.objectives[0]))
            if self.phenotype == 1 and self.epoch == 1 :
                with open(self.file_name_data,"w") as file:
                    file.write("{} {} {} {} {}\n".format("epoch","iter","variables","fitness", "t_compilation"))
            with open(self.file_name_data,"a") as file:
                file.write("{:03} {:03} {} {} {}\n"\
                   .format(self.epoch,self.phenotype,solution.variables,solution.objectives[0], t_elapsed_compilation))
        return solution

    def get_onebyone(self):
        return self.llvm.get_onebyone()

    def get_name(self):
        return "optimizationLLVMproblem"
    
    ### FOR TERMINATION CRITERION ###
    def update(self, *args, **kwargs):
        self.evaluations = kwargs['EVALUATIONS']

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
