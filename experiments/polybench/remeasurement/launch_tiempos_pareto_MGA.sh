#!/bin/bash

cluster="1"

# Iterar sobre los valores específicos
for ((i=0;i<15;i++)) 
do
    echo "python main_tiempos_pareto_MGA.py $i"
    screen -dm python main_tiempos_pareto_MGA.py $i
done