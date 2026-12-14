# HTTP Adapter til overførsel af produktdata
# til AX og Product Tool

import json
import os

from urllib.request import Request, urlopen
from urllib.error import HTTPError, URLError
from uuid import UUID
from urllib.parse import urlsplit

from domain.product_data import ProductData

from domain.product_integration_service import (
    IntegrationDestination,
    ProductIntegrationService
)

from infrastructure.acl.ax_outbound_translator import (
    AXOutboundTranslator
)

from infrastructure.acl.product_tool_outbound_translator import (
    ProductToolOutboundTranslator
)


# Exception ved fejlet systemintegration
class IntegrationError(RuntimeError):
    pass


# Implementerer vores Integration Port
class HTTPIntegrationAdapter(ProductIntegrationService):

    def __init__(
        self,
        ax_url: str | None = None,
        product_tool_url: str | None = None,
        timeout: float = 5.0
    ):

        # URL'er kan konfigureres gennem environment variables
        self.ax_url = (
            ax_url or os.getenv(
                "AX_API_URL",
                "http://127.0.0.1:8004"
            )
        ).rstrip("/")

        self.product_tool_url = (
            product_tool_url or os.getenv(
                "PRODUCT_TOOL_API_URL",
                "http://127.0.0.1:8005"
            )
        ).rstrip("/")

        self.timeout = timeout

                # Tillader kun HTTP og HTTPS til systemintegration
        for url in (self.ax_url, self.product_tool_url):
            parsed_url = urlsplit(url)

            if (
                parsed_url.scheme not in ("http", "https")
                or not parsed_url.hostname
            ):
                raise ValueError(
                    "Integration URL must use HTTP or HTTPS"
                )

    def transfer(
        self,
        submission_id: str,
        product_data: ProductData,
        destination: IntegrationDestination
    ) -> None:

        # Kontrollerer Submission ID
        submission_id = str(UUID(submission_id))

        # Vælger destinationssystem og relevant ACL
        if destination == IntegrationDestination.AX:

            base_url = self.ax_url

            payload = AXOutboundTranslator.translate(
                product_data
            )

        elif destination == IntegrationDestination.PRODUCT_TOOL:

            base_url = self.product_tool_url

            payload = ProductToolOutboundTranslator.translate(
                product_data
            )

        else:
            raise ValueError("Unknown integration destination")

        # Konverterer produktdata til JSON
        body = json.dumps(
            payload,
            allow_nan=False
        ).encode("utf-8")

        # PUT understøtter idempotente overførsler
        request = Request(
            url=f"{base_url}/products/{submission_id}",
            data=body,
            headers={
                "Content-Type": "application/json",
                "Accept": "application/json"
            },
            method="PUT"
        )

        try:

            # URL-protokoller valideres i __init__.
            # Destinationer styres af systemkonfigurationen.
            with urlopen(  # nosec B310
                request,
                timeout=self.timeout
            ) as response:

                if response.status != 200:
                    raise IntegrationError(
                        f"{destination.value}: "
                        f"Unexpected HTTP status {response.status}"
                    )

                result = json.loads(
                    response.read().decode("utf-8")
                )

                # Kontrollerer at destinationssystemet
                # har bekræftet den korrekte registrering
                if (
                    not isinstance(result, dict)
                    or result.get("status") != "succeeded"
                    or result.get("submission_id") != submission_id
                ):
                    raise IntegrationError(
                        f"{destination.value}: "
                        "Invalid registration confirmation"
                    )

        except HTTPError as error:

            raise IntegrationError(
                f"{destination.value}: HTTP {error.code}"
            ) from error

        except (URLError, TimeoutError, OSError) as error:

            raise IntegrationError(
                f"{destination.value}: Connection failed"
            ) from error

        except (ValueError, UnicodeError) as error:

            raise IntegrationError(
                f"{destination.value}: Invalid API response"
            ) from error

        
