#!/bin/bash

cluster="1"
n_individuos=(25 50 100 150 200 300 10)

for ((i=7;i<=7;i++)) 
do
    for ((j=1;j<=20;j++)) 
    do
        combined="${i}_${j}"
        n_ind="${n_individuos[i-1]}"
        echo python main_optimizacion.py $combined $cluster $n_ind
        screen -dm python main_optimizacion.py $combined $cluster $n_ind
    done
done
