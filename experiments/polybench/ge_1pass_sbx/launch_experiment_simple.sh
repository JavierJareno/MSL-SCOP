#!/bin/bash

name="simple"
# n_individuos=(25 50 100 150 200)

for ((j=1;j<=20;j++)) 
do
    combined="${name}_${j}"
    # n_ind="${n_individuos[i-1]}"
    echo python main_opt_grammar_simple.py $combined $j  
    screen -dm python main_opt_grammar_simple.py $combined $j  
done