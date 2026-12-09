#!/bin/bash

name="bloque"
# n_individuos=(25 50 100 150 200)

for ((j=1;j<=10;j++)) 
do
    combined="${name}_${j}"
    # n_ind="${n_individuos[i-1]}"
    echo python main_optimizacion_crossB_bloque.py $combined $j  
    screen -dm python main_optimizacion_crossB_bloque.py $combined $j  
done