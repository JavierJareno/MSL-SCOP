#!/bin/bash

cluster="1"

for ((i=0;i<=5;i++)) 
do
    for ((j=0;j<4;j++)) 
    do
        combined="${i}_${j}"
        echo "python main_tiempos_default.py $combined $cluster $i"
        screen -dm python main_tiempos_default.py $combined $cluster $i
    done
done
