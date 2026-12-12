import logging
from diagnostics import configure, DEV

try:
    configure()
    from platform_ui import configure_windows
    configure_windows()
    from interface import main
    main()
except Exception:
    logging.exception('Falha no arranque')
    from tkinter import messagebox
    log_name='dev.log' if DEV else 'motocut.log'
    messagebox.showerror('MotoCut', 'Não foi possível abrir a aplicação. Consulta %LOCALAPPDATA%\\MotoCut\\'+log_name+'.')
