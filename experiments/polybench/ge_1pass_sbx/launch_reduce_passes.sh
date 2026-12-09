#!/bin/bash

# cluster="1"
# n_individuos=(10 25 50 100 150 200 300)

for ((i=0;i<5;i++)) 
do
    for ((j=1;j<=3;j++)) 
    do
        combined="${i}_${j}"
        seed=$((i*5 + j))
        echo python main_reduce_pass.py $combined $seed $i
        screen -dm python main_reduce_pass.py $combined $seed $i
    done
done
