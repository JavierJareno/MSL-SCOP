import math 
from LlvmUtilsV4 import LlvmUtils
class regla_productora():
    def __init__(self, nombre : str) -> None:
        self.nombre = nombre        # Nombre del no terminal
        self.l_reglas = []          # Conjunto de reglas del no terminal
        pass
    
    def anadir_regla(self, l_expresion : list):
        self.l_reglas.append(l_expresion)   # Añadimos una nueva regla
    
    def consumir_codon(self, codon : int):  #Consumir un codon
        single = True
        if len(self.l_reglas) > 1:
            single = False
        regla = codon % len(self.l_reglas)
        return self.l_reglas[regla].copy(), single

    def imprimir_regla(self):
        print("{} ::=".format(self.nombre), end="")
        
        for regla in self.l_reglas:
            print(regla, end="|")

        print("\n")
    

class Gramatica():
    def __init__(self) -> None:
        self.dict_reglas = {}       # Diccionario de reglas
        self.codones_consumidos = 0     # Contador de codones consumidos en la ultima expresion
        pass

    def anadir_regla(self, n_regla : str, l_reglas : list):
        if not n_regla in self.dict_reglas:                         #Si no estaba en nuestro diccionario, la añadimos
            self.dict_reglas[n_regla] = regla_productora(n_regla)
        
        self.dict_reglas[n_regla].anadir_regla(l_reglas)
    
    # Comprueba si queda algun simbolo no terminal
    def quedan_no_terminales(self):
        res = False
        for regla in self.expresion:
            if regla in self.dict_reglas:
                res = True
        return res
    
    #Devuelve el indice del siguiente simbolo no terminal a evaluar
    def siguiente_regla(self):
        i = 0
        while self.expresion[i] not in self.dict_reglas:
            i+=1
        return i

    def crear_expresion(self, l_cromosoma : list, valor_wrapping : int):
        ind = 1
        tot_wraps = 0
        self.expresion, _ = self.dict_reglas["<expr>"].consumir_codon(l_cromosoma[0])
        self.codones_consumidos = 1
        while tot_wraps <= valor_wrapping and self.quedan_no_terminales():
            sig_NT = self.siguiente_regla()
            expr_aux, single = self.dict_reglas[self.expresion[sig_NT]].consumir_codon(l_cromosoma[ind])
            if not single: # Si no es un no terminal con 1 sola regla, se consume el codon
                self.codones_consumidos += 1
                ind +=1
                if ind == len(l_cromosoma):
                    ind = 0
                    tot_wraps+=1
            
            del self.expresion[sig_NT]
            
            expr_aux.reverse()
            for el in expr_aux:
                self.expresion.insert(sig_NT,el)

        if self.quedan_no_terminales():
            return None
        else:
            return self.expresion
        
    def imprimir_gramatica(self):
        for regla in self.dict_reglas:
            self.dict_reglas[regla].imprimir_regla()

    @staticmethod
    def eval_funcion(fun : str, p1 : float, p2 : float, p3 : str, x: float):
        val = 0 
        if fun == "K_G":
            val = math.exp(-p1*math.pow(p2-x,2))
        elif fun == "K_P":
            
            val = math.pow(p1*x+p2,int(p3))
        else:   # K_S
            val = math.tanh(p1*x+p2)
        return val
    
    @staticmethod
    def imprimir_expresion(expr : list):
        # l_passes = [int(x) for x in expr.split(" ")]
        passes = ""
        for pass_ in expr:
            passes += " {}".format(LlvmUtils.get_passes()[int(pass_)])

        return passes

    # Evalua la expresion final
    @staticmethod
    def evaluar_expresion(expr : list, x: float):
        ind = 0
        valor_final = 0
        
        while ind < len(expr):    # Recorremos toda la expresion
            # Extraemos el primer real
            r1 = eval("".join(expr[ind:ind+7]))
            ind += 7
            # Obtenemos la funcion y sus parametros
            fun = expr[ind]
            param1 = eval("".join(expr[ind+1:ind+7]))
            param2 = eval("".join(expr[ind+7:ind+13]))
            ind += 13
            param3 = expr[ind]
            ind += 1

            # Evaluamos la funcion
            r2 = Gramatica.eval_funcion(fun,param1,param2,param3, x)
            valor_final += r1*r2

        return valor_final

def crear_gramatica(file : str):
    curr_expr = ""
    gram : Gramatica = Gramatica()
    with open(file,"r") as f:
        for l in f.readlines():
            l = l.replace("\n","").replace(" ","")
            if "::=" in l:
                curr_expr = l.split("::=")[0]
                l = l.split("::=")[1]
            
            reglas_str = [l]
            if "|" in l:
                reglas_str = l.split("|")
                i = 0
                while i < len(reglas_str):
                    if len(reglas_str[i]) < 1:
                        del reglas_str[i]
                    else:
                        i+=1
                    
                        
            for regla in reglas_str:
                reglas_l = []
                i = 0

                expr_aux = ""
                while i < len(regla):
                    if "<" == regla[i]:
                        if len(expr_aux) > 0:
                            reglas_l.append(expr_aux)
                        expr_aux = "<"
                    elif ">" == regla[i]:
                        expr_aux += regla[i]
                        reglas_l.append(expr_aux)
                        expr_aux = ""
                    else:
                        expr_aux += regla[i]
                    i += 1

                if len(expr_aux) > 0:
                    reglas_l.append(expr_aux)
                
                # print("{} ::= {}".format(curr_expr,reglas_l))

                gram.anadir_regla(curr_expr,reglas_l)
    return gram



if __name__ == "__main__":
    # Ejemplo de uso
    gramatica_file = "gramatica_pass.txt"
    gram : Gramatica = crear_gramatica(gramatica_file)
    gram.imprimir_gramatica()

    cromosoma = [0, 4, 5, 4, 3, 0, 1, 5, 10, 3, 1, 12, 4, 10, -3, 8, 2, 0, 6, 9, 6, 4, 5, 8, 5, 1, 7, 4, 6, 11, 2, 3, 8, -4, 11, 3, 10, 4, 3, 9, 1, 4, -1, 6, 1, 8, 4, 0, 3, 2, 11, 4, 8, -1, 9, 10, 2, 7, 7, 7, 7, 7, 1, 1, -2, 11, 8, -1, 6, 5, 1, 5, 10, -1, 5]

    expr = gram.crear_expresion(cromosoma,2)
    Gramatica.imprimir_expresion(expr)
    
    print("Expr resultante")
    if expr:
        print(" ".join(expr))

        # Gramatica.evaluar_expresion(expr,2)
        Gramatica.imprimir_expresion(expr)
