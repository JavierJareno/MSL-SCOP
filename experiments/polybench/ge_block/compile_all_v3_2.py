from distutils.errors import CompileError
from os import listdir,mkdir
from os.path import isfile,isdir
from os import getcwd
import subprocess

__autor__="Jesús Morales Millán"
__contact__="jesus.morales@uca.es"

def allinone(route:str,source_bench_bc:str,passes, target_bench_bc='') -> bool:
    result = True

    if isinstance(passes,list):
        passes = ' '.join(passes)

    if target_name_bench=='':
        target_name_bench=source_bench_bc

    cmd = subprocess.Popen("{}opt {} {} -o {}".format(\
        route,passes,source_bench_bc,target_bench_bc),\
        shell=True,stdout=subprocess.DEVNULL,\
        stderr=subprocess.DEVNULL)
    try:
        cmd.wait(timeout=20)
    except:
        if cmd.returncode != 0:
            cmd.kill()
            result = False

    if result and cmd.returncode != 0:
        result = False

    return result

def onebyone(route:str, source_bench_bc:str,passes, target_bench_bc='') -> bool:
    result = True

    if isinstance(passes,str):
        passeslist = passes.split(' ')

    if target_name_bench=='':
        target_name_bench=source_bench_bc
    
    for llvm_pass in passeslist:
        cmd = subprocess.Popen("{}opt {} {} -o {}".format(
            route,llvm_pass,source_bench_bc,target_bench_bc),
            shell=True,stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL)
        try:
            cmd.wait(timeout=10)
        except:
            if cmd.returncode != 0:
                cmd.kill()
                result = False
    
    if result and cmd.returncode != 0:
        result = False

    return result

def apply_passes(passes:list, source_bc:str, target_bc:str, target_as_source_with_prefix_mod: bool):
    if not isinstance(passes,str) and not isinstance(passes,list):
        raise ValueError("Los passes tienen un valor incorrecto")

    if passes!=[]:
        if target_as_source_with_prefix_mod:
            target_bc='/'.join(source_bc.split('/')[:-1])+'/mod_'+source_bc.split('/')[-1]
        
        copy_bc=False
        if source_bc==target_bc:
            copy_bc=True
            source_bc='/'.join(source_bc.split('/')[:-1])+'/copy_'+source_bc.split('/')[-1]
            subprocess.call(["cp",target_bc,source_bc],shell=False)
        else:
            subprocess.call(["cp",source_bc,target_bc],shell=False)
        
        result=allinone("",target_bc,passes)
        if not result:
            subprocess.call(["cp", source_bc, target_bc],shell=False)

            result=onebyone("",target_bc,passes)

            if not result:
                raise CompileError("Error al aplicar passes")
        
        if copy_bc:
            subprocess.call(["rm",source_bc],shell=False)

def compile_all(route_bench,flags=[]):
    """
    Compila todos los benchmarks de todas las suites de la carpeta route_bench usando los flags especificados.
    """
    if route_bench[-1]!='/':
        route_bench+='/'
    
    suite_dir=[]
    bench_dir=[]
    for f in listdir(route_bench):
        if isdir(route_bench+f) and 'bc' not in f and 'binaries' not in f:
            suite_dir+=[f]
            bench_dir+=[f+'/'+f_ for f_ in listdir(route_bench+f) if isdir(route_bench+f+'/'+f_)]

    if not isdir(route_bench+'binaries'):
        mkdir(route_bench+'binaries')

    if not isdir(route_bench+'bc'):
        mkdir(route_bench+'bc')

    for aux_dir in suite_dir:
        if not isdir(route_bench+'binaries/'+aux_dir):
            mkdir(route_bench+'binaries/'+aux_dir)
        if not isdir(route_bench+'bc/'+aux_dir):
            mkdir(route_bench+'bc/'+aux_dir)

    for aux_dir in bench_dir:
        files_c_=[route_bench+aux_dir+'/'+f for f in listdir(route_bench+aux_dir) if f[-2:]=='.c']

        other_files=[route_bench+aux_dir+'/'+f for f in listdir(route_bench+aux_dir)\
            if (f[-2:]!='.c' and f[-2:]!='.h' and f[-4:]!='.cpp' and f[-4:]!='.hpp'\
            and isfile(route_bench+aux_dir+'/'+f) and f[-5:]!='.cold' and "README" not in f) or (isdir(route_bench+aux_dir+'/'+f))]

        if not isdir(route_bench+'binaries/'+aux_dir):
            mkdir(route_bench+'binaries/'+aux_dir)
        if not isdir(route_bench+'bc/'+aux_dir):
            mkdir(route_bench+'bc/'+aux_dir)
        
        
        subprocess.call(["clang","-c","-O0","-lm","-Xclang","-disable-O0-optnone","-w","-emit-llvm"]\
            +files_c_,shell=False)

        list_bc=[f.split('/')[-1][:-2]+'.bc' for f in files_c_]
        
        subprocess.call(["llvm-link-9"]+list_bc+["-o",route_bench+"bc/"+aux_dir+'/'+\
            aux_dir.split('/')[-1]+'.bc']\
            ,shell=False)

        subprocess.call(["rm"]+list_bc,shell=False)


        apply_passes(passes=flags,\
        source_bc=route_bench+"bc/"+aux_dir+'/'+aux_dir.split('/')[-1]+'.bc',\
        target_bc=route_bench+"bc/"+aux_dir+'/'+aux_dir.split('/')[-1]+'.bc',\
        target_as_source_with_prefix_mod=False)

        subprocess.call(["clang","-lm","-w","-O0",\
            route_bench+"bc/"+aux_dir+'/'+aux_dir.split('/')[-1]+'.bc',\
            "-o",\
            route_bench+"binaries/"+aux_dir+'/'+aux_dir.split('/')[-1]],shell=False)

        if other_files!=[]:
            for other_file in other_files:
                subprocess.call(["cp","-r",other_file,route_bench+"binaries/"+aux_dir],shell=False)
                subprocess.call(["cp","-r",other_file,route_bench+"bc/"+aux_dir],shell=False)

def compile_one_bench(route_bench,route_single_bench,flags=[]):
    if route_bench[-1]!='/':
        route_bench+='/'

    if route_single_bench[-1]=='/':
        route_single_bench=route_single_bench[:-1]
    
    split_route=route_single_bench.split('/')

    if len(split_route)!=2 and len(split_route)!=3:
        raise ValueError('Ruta del benchmark no definida correctamente.')
    
    if len(split_route)==3:
        route_single_bench+='/'.join(split_route[:-1])

    if not isdir(route_bench+'binaries'):
        mkdir(route_bench+'binaries')

    if not isdir(route_bench+'bc'):
        mkdir(route_bench+'bc')
    
    for aux_dir in [split_route[0],route_single_bench]:
        if not isdir(route_bench+'binaries/'+aux_dir):
            mkdir(route_bench+'binaries/'+aux_dir)
        if not isdir(route_bench+'bc/'+aux_dir):
            mkdir(route_bench+'bc/'+aux_dir)
    
    files_c_=[route_bench+route_single_bench+'/'+f for f in listdir(route_bench+route_single_bench) if f[-2:]=='.c']

    other_files=[route_bench+route_single_bench+'/'+f for f in listdir(route_bench+route_single_bench)\
        if (f[-2:]!='.c' and f[-2:]!='.h' and f[-4:]!='.cpp' and f[-4:]!='.hpp'\
        and isfile(route_bench+route_single_bench+'/'+f) and f[-5:]!='.cold' and "README" not in f) or (isdir(route_bench+route_single_bench+'/'+f))]

    if not isdir(route_bench+'binaries/'+route_single_bench):
        mkdir(route_bench+'binaries/'+route_single_bench)
    if not isdir(route_bench+'bc/'+route_single_bench):
        mkdir(route_bench+'bc/'+route_single_bench)
    
    subprocess.call(["clang","-c","-O0","-lm","-Xclang","-disable-O0-optnone","-w","-emit-llvm"]\
        +files_c_,shell=False)

    list_bc=[f.split('/')[-1][:-2]+'.bc' for f in files_c_]
    
    subprocess.call(["llvm-link-9"]+list_bc+["-o",route_bench+"bc/"+route_single_bench+'/'+\
        route_single_bench.split('/')[-1]+'.bc']\
        ,shell=False)

    subprocess.call(["rm"]+list_bc,shell=False)


    apply_passes(passes=flags,\
        source_bc=route_bench+"bc/"+route_single_bench+'/'+route_single_bench.split('/')[-1]+'.bc',\
        target_bc=route_bench+"bc/"+route_single_bench+'/'+route_single_bench.split('/')[-1]+'.bc',\
        target_as_source_with_prefix_mod=False)
    
    subprocess.call(["clang","-lm","-w","-O0",\
        route_bench+"bc/"+route_single_bench+'/'+route_single_bench.split('/')[-1]+'.bc',\
        "-o",\
        route_bench+"binaries/"+route_single_bench+'/'+route_single_bench.split('/')[-1]],shell=False)

    if other_files!=[]:
        for other_file in other_files:
            subprocess.call(["cp","-r",other_file,route_bench+"binaries/"+route_single_bench],shell=False)
            subprocess.call(["cp","-r",other_file,route_bench+"bc/"+route_single_bench],shell=False)


def apply_flags_and_recompile_already_compiled_benchmark(route_bench,route_single_bench,flags,route_target_bench,\
    target_as_source_with_prefix_mod):
    if route_bench[-1]!='/':
        route_bench+='/'

    if route_single_bench[-1]=='/':
        route_single_bench=route_single_bench[:-1]
    
    split_route=route_single_bench.split('/')

    if len(split_route)!=2 and len(split_route)!=3:
        raise ValueError('Ruta del benchmark no definida correctamente.')
    
    if len(split_route)==2:
        route_single_bench+='/'+split_route[-1]
    
    if route_target_bench=='':
        route_target_bench='/'.join(route_single_bench.split('/')[:-1])+'/mod_'+route_single_bench.split('/')[-1]

    apply_passes(passes=flags,\
        source_bc=route_bench+"bc/"+route_single_bench+'.bc',\
        target_bc=route_bench+"bc/"+route_target_bench+'.bc',\
        target_as_source_with_prefix_mod=target_as_source_with_prefix_mod)
    
    subprocess.call(["clang","-lm","-w","-O0",\
        route_bench+"bc/"+route_target_bench+'.bc',\
        "-o",\
        route_bench+"binaries/"+route_single_bench],shell=False)

def get_benchmarks_available_in_requested_format(route_bench):
    if route_bench[-1]!='/':
        route_bench+='/'

    bench_list=[]
    for f_ in listdir(route_bench):
        bench_list+=[f_+'/'+f for f in listdir(route_bench+f_) if isdir(route_bench+f_+'/'+f)]
    return bench_list