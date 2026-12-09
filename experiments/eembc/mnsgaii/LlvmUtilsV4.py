# v4 version
# minor issues fixed

from subprocess import DEVNULL, STDOUT, check_call, call
import os
import subprocess
import time
from shutil import copy as copyfile
import sys
import numpy as np
import re
import json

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
        self.safe_jobid = re.sub(r"[^A-Za-z0-9_.-]+", "_", str(jobid))
        self.artifact_counter = 0
        self.current_artifact_id = self.safe_jobid
        self.artifact_log_path = "./output/artifacts_{}.jsonl".format(self.safe_jobid)
        self.onebyones = 0
        self.useperf = useperf

    def new_artifact_id(self) -> str:
        self.artifact_counter += 1
        self.current_artifact_id = "{}_p{}_e{}_n{}".format(
            self.safe_jobid,
            os.getpid(),
            self.artifact_counter,
            time.time_ns(),
        )
        return self.current_artifact_id

    def artifact_dir(self) -> str:
        return "{}{}".format(self.basepath, self.source.rsplit("/", 1)[0] + "/")

    def artifact_path(self, prefix: str, suffix: str, artifact_id: str = None) -> str:
        artifact_id = artifact_id or self.current_artifact_id
        return "{}{}_{}{}".format(self.artifact_dir(), prefix, artifact_id, suffix)

    def cleanup_artifacts(self, artifact_id: str = None) -> None:
        artifact_id = artifact_id or self.current_artifact_id
        for path in [
            self.artifact_path("optimized", ".bc", artifact_id),
            self.artifact_path("optimized_end", ".bc", artifact_id),
            self.artifact_path("exec", ".o", artifact_id),
            self.artifact_path("optimized", ".ll", artifact_id),
        ]:
            try:
                os.remove(path)
            except FileNotFoundError:
                pass

    def artifact_paths(self, artifact_id: str = None) -> dict:
        artifact_id = artifact_id or self.current_artifact_id
        return {
            "optimized_bc": self.artifact_path("optimized", ".bc", artifact_id),
            "optimized_end_bc": self.artifact_path("optimized_end", ".bc", artifact_id),
            "executable": self.artifact_path("exec", ".o", artifact_id),
            "optimized_ll": self.artifact_path("optimized", ".ll", artifact_id),
        }

    def log_artifact_event(self, event: str, artifact_id: str = None, **extra) -> None:
        artifact_id = artifact_id or self.current_artifact_id
        payload = {
            "event": event,
            "timestamp": time.time(),
            "jobid": self.jobid,
            "artifact_id": artifact_id,
            "counter": self.artifact_counter,
            "pid": os.getpid(),
            "paths": self.artifact_paths(artifact_id),
        }
        payload.update(extra)
        try:
            os.makedirs(os.path.dirname(self.artifact_log_path), exist_ok=True)
            with open(self.artifact_log_path, "a") as file:
                file.write(json.dumps(payload, sort_keys=True, default=str))
                file.write("\n")
        except OSError:
            pass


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
        artifact_id = self.current_artifact_id
        if compiled:
            if self.useperf:
                cmd = subprocess.check_output("{}runtimes.sh {}exec_{}.o {}".format(
                        self.basepath,self.basepath,artifact_id,self.runs),shell=True)
                runtimes = np.array(cmd.decode("utf-8")[:-1].split(","),dtype=float)
                average = np.median(runtimes)
                self.cleanup_artifacts(artifact_id)
                self.log_artifact_event(
                    "runtime",
                    artifact_id,
                    compiled=True,
                    runs=self.runs,
                    elapsed_times=runtimes.tolist(),
                    fitness=average,
                    cleaned=True,
                    useperf=True,
                )
                #print("median : {}".format(average))
                #exit(1)
            else:                
                
                act_dir = os.getcwd()
                os.chdir(self.source.rsplit("/",1)[0])
                elapsed_time = []
                for _ in range(self.runs):
                    start_time = time.time()
                    check_call("{}exec_{}.o".format(self.basepath,artifact_id), stdout=DEVNULL, stderr=STDOUT)
                    end_time = time.time()
                    elapsed_time.append(end_time-start_time)

                os.chdir(act_dir)

                self.cleanup_artifacts(artifact_id)
                os.chdir(act_dir)

                average = max(elapsed_time)
                self.log_artifact_event(
                    "runtime",
                    artifact_id,
                    compiled=True,
                    runs=self.runs,
                    elapsed_times=elapsed_time,
                    fitness=average,
                    cleaned=True,
                )
        else:
            average = sys.maxsize
            self.cleanup_artifacts(artifact_id)
            self.log_artifact_event(
                "runtime",
                artifact_id,
                compiled=False,
                runs=self.runs,
                fitness=average,
                cleaned=True,
            )
        return average

    def link_solution(self, passes : str) -> bool:
        artifact_id = self.new_artifact_id()

        self.cleanup_artifacts(artifact_id)
        copyfile("{}{}".format(self.basepath,self.source), self.artifact_path("optimized", ".bc", artifact_id))
        # os.system("ls")
        compiled = True # Para comprobar si se ha compilado correctamente
        t_elapsed = time.time()
        if self.toIR(passes, artifact_id):
            os.system("{}clang -lm -w -O0 -Wno-everything -disable-llvm-optzns -disable-llvm-passes -Xclang -disable-O0-optnone {}".format(
                       self.llvmpath,"{} -o {}".format(
                       self.artifact_path("optimized_end", ".bc", artifact_id), self.artifact_path("exec", ".o", artifact_id))))
            t_elapsed = time.time() - t_elapsed
            compiled = os.path.exists(self.artifact_path("exec", ".o", artifact_id))
        else:
            compiled = False
            t_elapsed = -1
        self.log_artifact_event(
            "compile",
            artifact_id,
            compiled=compiled,
            compilation_time=t_elapsed,
            passes=passes,
        )
        return compiled, t_elapsed



    # To get the number of lines of code
    def get_codelines(self,passes: str = '-O3',source: str = "optimized.bc",
                  output: str = "optimized.ll") -> int:
        artifact_id = self.new_artifact_id()
        source = "{}{}".format(self.basepath,source.replace(".bc","_{}.bc".format(artifact_id)))
        output = "{}{}".format(self.basepath,output.replace(".bc","_{}.bc".format(artifact_id)))
        if self.toIR(passes, artifact_id):
            self.toAssembly()
            with open("{}optimized_{}.ll".format(self.basepath,artifact_id),'r') as file:
                result = -len(file.readlines())
        else:
            result = 0
        self.cleanup_artifacts(artifact_id)
        return result

    # To apply transformations
    def toIR(self, passes: str = '-O3', jobid : str = "1") -> bool:
        if (os.path.exists(self.artifact_path("optimized", ".bc", jobid))):
            os.remove(self.artifact_path("optimized", ".bc", jobid))
        copyfile("{}{}".format(self.basepath,self.source), self.artifact_path("optimized", ".bc", jobid))
        result = self.allinone(passes,jobid)
        if not result:
            if (os.path.exists(self.artifact_path("optimized", ".bc", jobid))):
                os.remove(self.artifact_path("optimized", ".bc", jobid))
            if (os.path.exists(self.artifact_path("optimized_end", ".bc", jobid))):
                os.remove(self.artifact_path("optimized_end", ".bc", jobid))
            copyfile("{}{}".format(self.basepath,self.source), self.artifact_path("optimized_end", ".bc", jobid))
            
            result = self.onebyone(passes,jobid)
        return result

    # To transform from LLVM IR to assembly code
    def toAssembly(self, source: str = "optimized.bc", output: str = "optimized.ll"):
        source = "{}{}".format(self.basepath,source.replace(".bc","_{}.bc".format(self.current_artifact_id)))
        output = "{}{}".format(self.basepath,output.replace(".ll","_{}.ll".format(self.current_artifact_id)))
        os.system("{}llc {}{} -o {}{}".format(self.llvmpath,
                  self.basepath,source,self.basepath,output))

    # To apply transformations in one line
    def allinone(self, passes: str = '-O3', jobid : str = "1") -> bool:
        result = True
        # print("{}opt {} {}optimized_{}.bc -o {}optimized_{}.bc".format(
        #                         self.llvmpath,passes,self.basepath,jobid,self.basepath,
        #                         jobid))
        # print(os.listdir("./"))
        call("{}opt {} {} -o {}".format(
                                self.llvmpath, passes,self.artifact_path("optimized", ".bc", jobid),
                                self.artifact_path("optimized_end", ".bc", jobid)),shell=True)
        if (not os.path.exists(self.artifact_path("optimized_end", ".bc", jobid))):
                result = False
        return result
    
    # To apply transformations one by one
    def onebyone(self, passes: str = '-O3', jobid : str = "1") -> bool:
        result = True
        passeslist = passes.split(' ')
        self.onebyones += 1
        for llvm_pass in passeslist:
            cmd = subprocess.Popen("{}opt {} {} -o {}".format(
                                    self.llvmpath,llvm_pass, self.artifact_path("optimized_end", ".bc", jobid),
                                    self.artifact_path("optimized_end", ".bc", jobid)),shell=True,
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
