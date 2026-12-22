/home/jeremy/.venvs/project_on/bin/pyinstaller \
--noconfirm \
--clean \
--onedir \
--noconsole \
--hidden-import=PyQt5.sip \
--windowed \
-i "../resources/icon.ico" \
--add-data="../src/resources:resources/" \
--add-data="../src/core/static:core/static/" \
--add-data="../README.md:." \
--add-data="../README.html:." \
--distpath=~/Desktop/output/dist/projecton \
--workpath=~/Desktop/output/work/projecton \
--name=projecton \
../src/__main__.py
