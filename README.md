# Digital Wallet (Python, standard library only)

    python main.py            # CLI (data saved to data/wallet.json)
    python main.py --gui      # Tkinter GUI
    python main.py --memory   # no persistence
    python -m unittest discover -s tests -v

Layers: presentation -> services -> domain <- repositories. `main.py` is the composition root.
Money is integer piastres (`Money`), passwords are PBKDF2-hashed, transfers are atomic
(single commit via atomic JSON write), idempotent (`request_id`), fee/limit rules are pluggable.
