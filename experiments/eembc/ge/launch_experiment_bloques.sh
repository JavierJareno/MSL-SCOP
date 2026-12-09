#!/bin/bash

cluster="1"
# n_individuos=(25 50 100 150 200)

    for ((j=1;j<=8;j++)) 
    do
        # combined="${i}_${j}"
        # n_ind="${n_individuos[i-1]}"
        echo python main_optimizacion_bloques.py $j  
        screen -dm python main_optimizacion_bloques.py $j  
    done