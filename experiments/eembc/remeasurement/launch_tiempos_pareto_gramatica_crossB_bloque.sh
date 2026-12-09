#!/bin/bash

cluster="1"

# Iterar sobre los valores específicos
for ((i=0;i<20;i++)) 
do
    echo "python main_tiempos_pareto_gramatica.py $i $cluster $i _crossB_bloque"
    screen -dm python main_tiempos_pareto_gramatica.py $i $cluster $i "_crossB_bloque"
done