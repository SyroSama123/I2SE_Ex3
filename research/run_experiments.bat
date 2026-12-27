@echo off
setlocal
pushd "%~dp0.." || exit /b 1

for %%s in (42 43 44 45 46) do (
    for %%r in (0.05 0.10 0.18) do (
        echo Running seed %%s with arrival rate %%r

        py main.py alg_1 alg_eta alg_insertion alg_scan alg_look alg_standby_clean alg_standby_look --headless 1800 --rate %%r --seed %%s

        if errorlevel 1 (
            popd
            exit /b 1
        )
    )
)

echo All experiments completed.
popd
endlocal
