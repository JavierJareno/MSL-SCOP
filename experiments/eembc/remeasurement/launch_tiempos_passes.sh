#!/bin/bash

cluster="1"

# Iterar sobre los valores específicos
# for num in 25 50 100 150 200 300
for num in 10
do
    f_passes="./passes_GA_${num}.out"
    for ((i=0;i<=19;i++)) 
    do
        combined="${num}_${i}"
        echo "python main_tiempos_passes.py $combined $cluster $i $f_passes"
        screen -dm python main_tiempos_passes.py $combined $cluster $i $f_passes
    done
done