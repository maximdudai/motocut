import logging
from diagnostics import configure, DEV

try:
    configure()
    from platform_ui import configure_windows
    configure_windows()
    from interface import main
    main()
except Exception as exc:
    logging.exception('Falha no arranque')
    import ctypes
    log_name='dev.log' if DEV else 'motocut.log'
    ctypes.windll.user32.MessageBoxW(None,
        'Não foi possível abrir a MotoCUT. Volta a executar o instalador ou consulta %LOCALAPPDATA%\\MotoCut\\'+log_name,
        'MotoCUT',16)
