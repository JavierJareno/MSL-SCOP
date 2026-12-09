#!/bin/bash

cluster="1"

# Iterar sobre los valores específicos
for ((i=0;i<26;i++)) 
do
    echo "python main_tiempos_pareto_gramatica.py $i $cluster $i _crossB_simple"
    screen -dm python main_tiempos_pareto_gramatica.py $i $cluster $i "_crossB_simple"
done