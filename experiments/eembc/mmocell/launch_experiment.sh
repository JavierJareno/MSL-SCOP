#!/bin/bash

cluster="1"
# n_individuos=(25 50 100 150 200)

    for ((j=1;j<=15;j++)) 
    do
        # combined="${i}_${j}"
        # n_ind="${n_individuos[i-1]}"
        echo python main_optimizacion.py $j $cluster 
        screen -dm python main_optimizacion.py $j $cluster 
    done