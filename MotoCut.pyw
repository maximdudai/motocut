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
    from tkinter import messagebox
    log_name='dev.log' if DEV else 'motocut.log'
    if isinstance(exc, ImportError):
        messagebox.showerror('MotoCUT', 'Não foi possível carregar a interface. Executa Instalar interface.cmd e volta a abrir a app.')
    else:messagebox.showerror('MotoCut', 'Não foi possível abrir a aplicação. Consulta %LOCALAPPDATA%\\MotoCut\\'+log_name+'.')
