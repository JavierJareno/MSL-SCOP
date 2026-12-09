#!/bin/bash

cluster="1"

# Iterar sobre los valores específicos
for ((i=0;i<14;i++)) 
do
    echo "python main_tiempos_pareto_MO_CELL.py $i $cluster $i"
    screen -dm python main_tiempos_pareto_MO_CELL.py $i $cluster $i
done