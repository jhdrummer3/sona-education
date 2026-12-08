# SPDX-License-Identifier: GPL-3.0-or-later
{ lib
, stdenv
, python3
, gtk3
, gobject-introspection
, wrapGAppsHook3
, at-spi2-core
, adwaita-icon-theme
, gsettings-desktop-schemas
, speechd
, espeak-ng
}:

let
  pythonEnv = python3.withPackages (ps: [ ps.pygobject3 ]);
in
stdenv.mkDerivation {
  pname = "sona-education";
  version = "1.1.1";

  src = lib.fileset.toSource {
    root = ./.;
    fileset = lib.fileset.unions [ ./sona_education ./data ./README.md ./LICENSE ];
  };

  nativeBuildInputs = [ wrapGAppsHook3 gobject-introspection ];
  buildInputs = [
    gtk3
    at-spi2-core
    adwaita-icon-theme
    gsettings-desktop-schemas
    pythonEnv
  ];

  dontBuild = true;
  dontConfigure = true;

  installPhase = ''
    runHook preInstall

    mkdir -p $out/share/sona-education $out/bin \
             $out/share/applications $out/share/doc/sona-education
    cp -r sona_education $out/share/sona-education/
    install -Dm644 data/org.sona.Education.desktop \
      $out/share/applications/org.sona.Education.desktop
    install -Dm644 data/org.sona.Education.svg \
      $out/share/icons/hicolor/scalable/apps/org.sona.Education.svg
    install -Dm644 README.md $out/share/doc/sona-education/README.md
    install -Dm644 LICENSE $out/share/doc/sona-education/LICENSE

    cat > $out/bin/sona-education <<EOF
    #!${stdenv.shell}
    export PYTHONPATH=$out/share/sona-education:\$PYTHONPATH
    exec ${pythonEnv}/bin/python3 -m sona_education "\$@"
    EOF
    chmod +x $out/bin/sona-education

    runHook postInstall
  '';

  # Speech tools (spd-say / espeak-ng) must be on PATH at runtime.
  preFixup = ''
    gappsWrapperArgs+=(--prefix PATH : ${lib.makeBinPath [ speechd espeak-ng ]})
  '';

  meta = with lib; {
    description = "Accessible learning apps (writing, math, reading, spelling, typing, science, history) for blind and sighted learners";
    license = licenses.gpl3Plus;
    platforms = platforms.linux;
    mainProgram = "sona-education";
  };
}
