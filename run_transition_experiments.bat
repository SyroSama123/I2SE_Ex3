@echo off
setlocal

for %%s in (42 43 44 45 46) do (
    for %%r in (0.06 0.07 0.08 0.09) do (
        echo Running seed %%s with arrival rate %%r

        py main.py alg_insertion alg_look alg_scan --headless 1800 --rate %%r --seed %%s

        if errorlevel 1 exit /b 1
    )
)

echo All experiments completed.