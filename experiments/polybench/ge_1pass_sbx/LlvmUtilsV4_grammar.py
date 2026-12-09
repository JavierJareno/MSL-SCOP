# v4 version
# minor issues fixed

from subprocess import DEVNULL, STDOUT, check_call, call
import os
import subprocess
import time
from shutil import copy as copyfile
import sys
import numpy as np

class LlvmUtils():
    '''
    llvmpath = llvm path
    basepath = work path
    bechmark = benchmark folder name, has to be in work path
    generator = script to merge all benchmark suite
    source = name for benchmark IR code
    runs = how many times should the benchmark be run
    jobid = job identifier code
    '''

    def __init__(self, llvmpath: str = "", basepath: str = "./", benchmark: str = "polybench_small",
                 generator: str = "original_merged_generator.sh", source: str = "polybench_small_original.bc",
                 runs: int = 1, jobid: str = "", useperf : bool = False):
        print("ME INICIALIZO")
        
        self.llvmpath = llvmpath
        self.basepath = basepath
        self.benchmark = benchmark
        self.generator = generator
        self.source = source
        self.runs = runs
        self.jobid = jobid
        self.onebyones = 0
        self.useperf = useperf


    @staticmethod
    def get_passes() -> list:
        all_passes = ["-tti","-tbaa","-scoped-noalias","-assumption-cache-tracker","-targetlibinfo","-verify",
                      "-ee-instrument","-simplifycfg","-domtree","-sroa","-early-cse","-lower-expect",
                      "-profile-summary-info","-forceattrs","-inferattrs","-callsite-splitting","-ipsccp",
                      "-called-value-propagation","-attributor","-globalopt","-mem2reg","-deadargelim",
                      "-basicaa","-aa","-loops","-lazy-branch-prob","-lazy-block-freq","-opt-remark-emitter",
                      "-instcombine","-basiccg","-globals-aa","-prune-eh","-inline","-functionattrs",
                      "-argpromotion","-memoryssa","-early-cse-memssa","-speculative-execution","-lazy-value-info",
                      "-jump-threading","-correlated-propagation","-aggressive-instcombine","-libcalls-shrinkwrap",
                      "-branch-prob","-block-freq","-pgo-memop-opt","-tailcallelim","-reassociate",
                      "-loop-simplify","-lcssa-verification","-lcssa","-scalar-evolution","-loop-rotate","-licm",
                      "-loop-unswitch","-indvars","-loop-idiom","-loop-deletion","-loop-unroll","-mldst-motion",
                      "-phi-values","-memdep","-gvn","-memcpyopt","-sccp","-demanded-bits","-bdce","-dse",
                      "-postdomtree","-adce","-barrier","-elim-avail-extern","-rpo-functionattrs","-globaldce",
                      "-float2int","-loop-accesses","-loop-distribute","-loop-vectorize","-loop-load-elim",
                      "-slp-vectorizer","-transform-warning","-alignment-from-assumptions","-strip-dead-prototypes",
                      "-constmerge","-loop-sink","-instsimplify","-div-rem-pairs",""]
        return all_passes

    # To convert the original benchmark into LLVM IR
    def benchmark_link(self) -> None:
        os.chdir("{}{}/".format(self.basepath,self.benchmark))
        os.system("./{} {}".format(self.generator,self.llvmpath))
        copyfile("{}".format(self.source),"../{}".format(self.source))
        os.chdir("../")

    # To get the runtime
    def get_runtime(self, compiled : bool = False) -> float:
        average = 0.0
        if compiled:
            if self.useperf:
                cmd = subprocess.check_output("{}runtimes.sh {}exec_{}.o {}".format(
                        self.basepath,self.basepath,self.jobid,self.runs),shell=True)
                runtimes = np.array(cmd.decode("utf-8")[:-1].split(","),dtype=float)
                average = np.median(runtimes)
                #print("median : {}".format(average))
                #exit(1)
            else:                
                
                act_dir = os.getcwd()
                os.chdir(self.source.rsplit("/",1)[0])
                elapsed_time = []
                for _ in range(self.runs):
                    start_time = time.time()
                    check_call("{}exec_{}.o".format(self.basepath,self.jobid), stdout=DEVNULL, stderr=STDOUT)
                    end_time = time.time()
                    elapsed_time.append(end_time-start_time)

                os.chdir(act_dir)

                os.system("rm {}/optimized_end_{}.bc".format(self.source.rsplit("/",1)[0],self.jobid))
                os.system("rm {}/optimized_{}.bc".format(self.source.rsplit("/",1)[0],self.jobid))
                os.system("rm {}/exec_{}.o".format(self.source.rsplit("/",1)[0],self.jobid))
                os.chdir(act_dir)

                average = max(elapsed_time)
        else:
            average = sys.maxsize
        return average


    def link_solution(self, passes, l_passes_int) -> bool:
        # jobid = tupla[0]
        # problem = tupla[2]
        # passes, l_passes_int  = problem.get_passes_solution(tupla[1])
        # llvm = problem.llvm

        # if not passes:
        #     print("Supera valor wrap")
        if (os.path.exists("{}optimized_end_{}.bc".format(self.basepath,self.jobid))):
            os.remove("{}optimized_end_{}.bc".format(self.basepath,self.jobid))
        if (os.path.exists("{}optimized_{}.bc".format(self.basepath,self.jobid))):
            os.remove("{}optimized_{}.bc".format(self.basepath,self.jobid))
        copyfile("{}{}".format(self.basepath,self.source),"{}{}optimized_{}.bc".format(self.basepath,self.source.rsplit("/",1)[0] + "/",self.jobid))
        # os.system("ls")
        compiled = True # Para comprobar si se ha compilado correctamente
        t_elapsed = time.time()
        if passes and self.toIR(passes, self.jobid):
            l_passes_int = [int(x) for x in l_passes_int]
            os.system("{}clang-9 -lm -w -O0 -Wno-everything -disable-llvm-optzns -disable-llvm-passes -Xclang -disable-O0-optnone {}".format(
                       self.llvmpath,"{}{}optimized_end_{}.bc -o {}{}exec_{}.o > /dev/null 2>&1".format(
                       self.basepath, self.source.rsplit("/",1)[0] + "/",self.jobid,self.basepath,self.source.rsplit("/",1)[0] + "/",self.jobid)))
            t_elapsed = time.time() - t_elapsed
        else:
            compiled = False
            t_elapsed = -1
        return compiled, l_passes_int, t_elapsed



    # To get the number of lines of code
    def get_codelines(self,passes: str = '-O3',source: str = "optimized.bc",
                  output: str = "optimized.ll") -> int:
        source = "{}{}".format(self.basepath,source.replace(".bc","_{}.bc".format(self.jobid)))
        output = "{}{}".format(self.basepath,output.replace(".bc","_{}.bc".format(self.jobid)))
        if self.toIR(passes):
            self.toAssembly()
            with open("{}optimized_{}.ll".format(self.basepath,self.jobid),'r') as file:
                result = -len(file.readlines())
        else:
            result = 0
        return result

    # To apply transformations
    def toIR(self, passes: str = '-O3', jobid : str = "1") -> bool:
        if (os.path.exists("{}optimized_{}.bc".format(self.basepath + self.source.rsplit("/",1)[0] + "/",jobid))):
            os.remove("{}optimized_{}.bc".format(self.basepath + self.source.rsplit("/",1)[0] + "/",jobid))
        copyfile("{}{}".format(self.basepath,self.source),"{}{}optimized_{}.bc".format(self.basepath,self.source.rsplit("/",1)[0] + "/",jobid))
        result = self.allinone(passes,jobid)
        if not result:
            if (os.path.exists("{}optimized_{}.bc".format(self.basepath + self.source.rsplit("/",1)[0] + "/",jobid))):
                os.remove("{}optimized_{}.bc".format(self.basepath + self.source.rsplit("/",1)[0] + "/",jobid))
            if (os.path.exists("{}optimized_end_{}.bc".format(self.basepath + self.source.rsplit("/",1)[0] + "/",jobid))):
                os.remove("{}optimized_end_{}.bc".format(self.basepath + self.source.rsplit("/",1)[0] + "/",jobid))
            copyfile("{}{}".format(self.basepath,self.source),"{}{}optimized_end_{}.bc".format(self.basepath,self.source.rsplit("/",1)[0] + "/",jobid))
            
            result = self.onebyone(passes,jobid)
        return result

    # To transform from LLVM IR to assembly code
    def toAssembly(self, source: str = "optimized.bc", output: str = "optimized.ll"):
        source = "{}{}".format(self.basepath,source.replace(".bc","_{}.bc".format(self.jobid)))
        output = "{}{}".format(self.basepath,output.replace(".ll","_{}.ll".format(self.jobid)))
        os.system("{}llc {}{} -o {}{}".format(self.llvmpath,
                  self.basepath,source,self.basepath,output))

    # To apply transformations in one line
    def allinone(self, passes: str = '-O3', jobid : str = "1") -> bool:
        result = True
        # print("{}opt {} {}optimized_{}.bc -o {}optimized_{}.bc".format(
        #                         self.llvmpath,passes,self.basepath,jobid,self.basepath,
        #                         jobid))
        # print(os.listdir("./"))
        call("{}opt {} {}optimized_{}.bc -o {}optimized_end_{}.bc".format(
                                self.llvmpath, passes,self.basepath+self.source.rsplit("/",1)[0] + "/",jobid,self.basepath+self.source.rsplit("/",1)[0] + "/",
                                jobid),shell=True)
        if (not os.path.exists("{}optimized_end_{}.bc".format(self.basepath + self.source.rsplit("/",1)[0] + "/",jobid))):
                result = False
        return result
    
    # To apply transformations one by one
    def onebyone(self, passes: str = '-O3', jobid : str = "1") -> bool:
        result = True
        passeslist = passes.split(' ')
        self.onebyones += 1
        for llvm_pass in passeslist:
            cmd = subprocess.Popen("{}opt {} {}optimized_end_{}.bc -o {}optimized_end_{}.bc".format(
                                    self.llvmpath,llvm_pass, self.basepath +self.source.rsplit("/",1)[0] + "/",jobid,
                                    self.basepath +self.source.rsplit("/",1)[0] + "/",jobid),shell=True,
                                    stderr=subprocess.DEVNULL)
            try:
                cmd.wait(timeout=5)
            except subprocess.TimeoutExpired as e:
                cmd.kill()
                print('Error {}'.format(e),file=sys.stderr)
                print('Sentence: {}'.format(passes),file=sys.stderr)
                result = False
        return result
        
    # To get the number of time onebyone is run
    def get_onebyone(self):
        return self.onebyones

    # To add a file to the output file
    @staticmethod
    def mergeDict(input_: str,output_: str):
        dic = dict()
        LlvmUtils.fileToDictionary(input_,dic)
        LlvmUtils.fileToDictionary(output_,dic)
        LlvmUtils.dictionaryToFile(output_,dic)

    # File to dictionary
    @staticmethod
    def fileToDictionary(input_: str, dic: list):
        with open(input_,"r") as file:
                lines = file.readlines()
                for line in lines:
                    index = line.rfind(',')
                    key = "["+"{}".format(line[:index])+"]"
                    value = "{}".format(line[index+1:])[:-1]
                    dic.update({key: value})

    # Dictionary to file
    @staticmethod
    def dictionaryToFile(filename: str, dic: list):
        print("Guardo en " + filename)
        with open(filename,"w") as file:
                for keys,values in dic.items():
                    key = '{}'.format(keys).replace("[","").replace("]","")
                    key = '{}'.format(key).replace(", ",",")
                    file.write('{},{}\n'.format(key,values))

    # To encode file from passes to integers
    @staticmethod
    def encode(input_: str, output_: str):
        with open(input_,'r') as inputfile:
            lines = inputfile.readlines()
            with open(output_,'w') as ouputfile:
                for line in lines:
                    index = line.rfind(',')
                    keys = "{}".format(line[:index]).split(",")
                    value = "{}".format(line[index+1:])[:-1]
                    newkey = ""
                    for key in keys:
                        newkey += '{},'.format(LlvmUtils.get_passes().index(key))
                    ouputfile.write('{}{}\n'.format(newkey,value))

    # To decode file from integers to passes
    @staticmethod
    def decode(input_: str,output_: str):
        with open(input_,'r') as inputfile:
            lines = inputfile.readlines()
            with open(output_,'w') as ouputfile:
                for line in lines:
                    index = line.rfind(',')
                    keys = "{}".format(line[:index]).split(",")
                    value = "{}".format(line[index+1:])[:-1]
                    newkey = ""
                    for key in keys:
                        newkey += '{},'.format(LlvmUtils.get_passes()[int(key)])
                    ouputfile.write('{}{}\n'.format(newkey,value))



    

                
                    

