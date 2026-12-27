@echo off
setlocal
pushd "%~dp0.." || exit /b 1

rem Focus on the single-car, original tower and zoned high-rise workloads.
rem Use fresh seeds; optional arguments replace the default lists.
set "BUILDINGS=residential_single tower highrise_zoned"
set "SEEDS=61 62 63"
set "RATES=0.08 0.18"
set "ALGORITHMS=alg_look alg_hybrid_insertion alg_hybrid_look alg_adaptive alg_nn_adaptive alg_nn_traffic alg_age_adaptive alg_age_look alg_soft_age_adaptive alg_soft_age_look"
set "DURATION=1800"

if not "%~1"=="" set "BUILDINGS=%~1"
if not "%~2"=="" set "SEEDS=%~2"
if not "%~3"=="" set "RATES=%~3"

for %%b in (%BUILDINGS%) do (
    if not exist "research\buildings\%%b.json" (
        echo Building configuration not found: %%b
        popd
        exit /b 1
    )
    for %%r in (%RATES%) do (
        for %%s in (%SEEDS%) do (
            echo.
            echo Building: %%b ^| Rate: %%r ^| Seed: %%s
            py main.py %ALGORITHMS% --config "research\buildings\%%b.json" --headless %DURATION% --rate %%r --seed %%s
            if errorlevel 1 (
                echo Experiment failed. Previous completed sessions are preserved.
                popd
                exit /b 1
            )
        )
    )
)

echo.
echo All soft age-based experiments completed. Results are in sessions.
popd
endlocal
