# Importerer biblioteker til beregning af afledte features
import numpy as np
import pandas as pd


# Afledte features, som modellen anvender.
# Features er valgt på forhånd ud fra evalueringens observationer
# og er ikke justeret efter testresultater.
#
# Rækkefølgen skal være den samme ved træning og anvendelse.
DERIVED_FEATURES = [
    "log_weight",      # logaritmen udjævner skæve fordelinger
    "log_height",
    "log_width",
    "log_length",
    "log_volume",      # samlet størrelse: gør mål-i-mm-fejl tydelige
    "log_density",     # vægt pr. volumen: gør vægtfejl tydelige
    "log_hl_ratio",    # højde/længde: gør ombyttede mål tydelige
    "log_wl_ratio"     # bredde/længde: gør proportionsfejl tydelige
]


# Omregner rå produktmål til afledte features.
# Alle input skal være positive tal (valideres af adapteren).
def build_features(raw: pd.DataFrame) -> pd.DataFrame:

    volume = raw["height_cm"] * raw["width_cm"] * raw["length_cm"]

    return pd.DataFrame({
        "log_weight": np.log(raw["weight_g"]),
        "log_height": np.log(raw["height_cm"]),
        "log_width": np.log(raw["width_cm"]),
        "log_length": np.log(raw["length_cm"]),
        "log_volume": np.log(volume),
        "log_density": np.log(raw["weight_g"] / volume),
        "log_hl_ratio": np.log(raw["height_cm"] / raw["length_cm"]),
        "log_wl_ratio": np.log(raw["width_cm"] / raw["length_cm"])
    }, columns=DERIVED_FEATURES)
