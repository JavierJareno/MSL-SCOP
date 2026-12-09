import os

if __name__ == "__main__":
    directorio = "./output_GA_Passes"
    directorio_resultados = "./results_GA_Passes"
    
    # Recorre todos los archivos en el directorio
    for archivo in os.listdir(directorio):
        # Verifica si "solutions" está en el nombre del archivo
        if "solutions" in archivo:
            res_file = f"results{archivo[9:]}"
            print(res_file)
            len_sol = archivo.split("_")[1]
            best_val = 500
            best_sequence = []
            with open(directorio + "/" + archivo,"r") as f:
                for l in f.readlines()[1:]:
                    valor = float(l.replace("\n","").split(" ")[-2])
                    # print(valor, splitted_line)

                    if valor < best_val:
                        best_sequence = eval("[" + l.replace("\n","").split("[")[1].split("]")[0] + "]")
                        best_val = valor
                        
            # print(best_val,best_sequence)
            file_res= directorio_resultados +"/" + f"{len_sol}.data"
            print(file_res)
            if not os.path.exists(file_res):
                open(file_res,"w").close()
            
            with open(file_res,"a") as f:
                f.write(f"{best_sequence} {best_val}\n")
                    # if "[" in l:
                    # print(float(splitted_line[2]))
                    # if float(splitted_line[2]) <= 5000:
                    #     objectives_2.append(float(splitted_line[2]))
                    #     objectives_1.append(int(splitted_line[3]))

                    #     _pass = eval(" ".join(splitted_line[5:]))
                    #     l_passes.append(_pass) 
