#!/bin/bash

cluster="1"
n_individuos=(10 25 50 100 150 200 300)

for ((i=5;i<=7;i++)) 
do
    for ((j=1;j<=5;j++)) 
    do
        combined="${i}_${j}"
        seed=$((i*6 + j))
        n_ind="${n_individuos[i-1]}"
        echo python main_optimizacion.py $combined $seed $n_ind
        screen -dm python main_optimizacion.py $combined $seed $n_ind
    done
done
