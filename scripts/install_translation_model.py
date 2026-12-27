"""Instala e verifica os modelos locais do VoxNexo (Whisper, MiniSBD e pacote Argos en→pt).

A instalação baixa os arquivos (rede) e confere o SHA-256 de cada um. O aplicativo em uso normal
não baixa nada. Para só verificar, sem rede:

    python scripts\\install_translation_model.py --check
"""

import sys

from tradutor_ao_vivo.model_installer import main

if __name__ == "__main__":
    sys.exit(main())
