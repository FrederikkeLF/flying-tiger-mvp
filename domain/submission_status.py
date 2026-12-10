# Importerer Enum, som bruges til at definere et fast sæt værdier
from enum import Enum


# Definerer de mulige statusser i en produktindsendelses livscyklus.
# Formålet er at sikre ensartede statusbetegnelser i hele løsningen
# og understøtte vores Ubiquitous Language.
class SubmissionStatus(str, Enum):

    RECEIVED = "received"                # Produktdata er modtaget
    VALIDATING = "validating"            # Produktdata kontrolleres
    PENDING_REVIEW = "pending_review"    # Afventer manuel gennemgang
    APPROVED = "approved"                # Produktdata er godkendt
    REJECTED = "rejected"                # Produktdata er afvist
    PUBLISHED = "published"              # Produktdata er publiceret