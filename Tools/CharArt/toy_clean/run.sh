#!/bin/bash
# run.sh "Cls:OldTex:NewTex ..." -- texture specks / wrong-UV faces / inverted faces / red left on the blue team
# (guide 16.17). Then in Unity: ImportAsset the new PNGs, ToyNightRun.BuildNew(cls), Preview before / after.
S="${TOY_CLEAN_WORK:?set TOY_CLEAN_WORK to a scratch folder with d/ and tex/}"
W=$(cygpath -w $S)
B="/c/Program Files/Blender Foundation/Blender 5.2/blender.exe"
CA="/e/UnityProjects/Brawl Fortress/Tools/CharArt"
TD="E:/UnityProjects/Brawl Fortress/Assets/Art/Characters/ToyDemo"
cd "$CA"
for item in $1; do
  IFS=: read cls old new <<< "$item"
  echo "=== $cls $old -> $new"
  [ -f blend/ToyN${cls}_preclean.blend ] || cp blend/ToyN$cls.blend blend/ToyN${cls}_preclean.blend   # backup once
  "$B" -b blend/ToyN$cls.blend --python "$CA/toy_clean/"clean_faces.py -- $cls $old "$W/d/${cls}_clean.json" 1 RBody,RBodyLod 2>&1 | grep -E "OBJ|Error|rror"
  "$B" -b blend/ToyN$cls.blend --python "$CA/toy_clean/"flip_faces.py -- $cls "$W/d/${cls}_flip.json" 1 2>&1 | grep -E "FLIP|rror" | tr '\n' ' '; echo
  "$B" -b blend/ToyN$cls.blend --python "$CA/toy_clean/"dump.py -- $cls "$W/d" 2>&1 | grep -E "Error"
  (cd $S && python "$CA/toy_clean/bluefix.py" "$W" $cls $old "$W/tex/${new}_blue.png" | head -1)
  cp "$TD/${old}_red.png" "$S/tex/${new}_red.png"
  "$B" -b blend/ToyN$cls.blend --python "$CA/toy_clean/"set_tex.py -- $new 2>&1 | grep -E "TEX|rror"   # export writes tex_name into build.json
  "$B" -b blend/ToyN$cls.blend --python "$CA/toy_clean/"export_cls.py -- $cls 2>&1 | grep -E "EXPORT|Error|rror" | cut -c1-200
  python "$CA/toy_clean/install.py" "$W" $cls $old $new
done
echo ALLDONE
