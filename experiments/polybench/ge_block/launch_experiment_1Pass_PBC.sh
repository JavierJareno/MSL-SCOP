#!/bin/bash

cluster="1"
# n_individuos=(25 50 100 150 200)

    for ((j=0;j<=30;j++)) 
    do
        # combined="${i}_${j}"
        # n_ind="${n_individuos[i-1]}"
        echo python main_optimizacion_1pass_PBC.py $j  
        screen -dm python main_optimizacion_1pass_PBC.py $j  
    done