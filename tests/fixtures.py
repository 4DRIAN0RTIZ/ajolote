"""Fictitious CFDI and config builders. RFCs are public SAT test RFCs."""

ISSUER_RFC = "XOJI740919U48"
CLIENT_RFC = "EKU9003173C9"
UUID_1 = "11111111-1111-4111-8111-111111111111"
UUID_2 = "22222222-2222-4222-8222-222222222222"

CONFIG = f"""
[issuer]
rfc = "{ISSUER_RFC}"
name = "PERSONA DE PRUEBA"

[clients.acme]
name = "CLIENTE FICTICIO, SA DE CV"
isr_retention_rate = 0.0125
iva_retention_rate = 0.106667

[clients.public]
name = "PUBLICO EN GENERAL"
isr_retention_rate = 0
iva_retention_rate = 0
"""


def cfdi(
    uuid=UUID_1,
    date="2026-06-15T10:30:00",
    kind="I",
    issuer=ISSUER_RFC,
    receiver_name="CLIENTE FICTICIO, SA DE CV",
    subtotal="1000.00",
    discount=None,
    currency="MXN",
    exchange_rate=None,
    version="4.0",
    method=None,
    total="1040.83",
    complement="",
    related=(),
    relation="01",
):
    discount_attr = f' Descuento="{discount}"' if discount else ""
    rate_attr = f' TipoCambio="{exchange_rate}"' if exchange_rate else ""
    method_attr = f' MetodoPago="{method}"' if method else ""
    if kind == "P" and not complement:
        complement = pagos(pago())
    related_xml = ""
    if related:
        items = "".join(f'<cfdi:CfdiRelacionado UUID="{item}"/>' for item in related)
        related_xml = (
            f'<cfdi:CfdiRelacionados TipoRelacion="{relation}">{items}</cfdi:CfdiRelacionados>'
        )
    return f"""<?xml version="1.0" encoding="UTF-8"?>
<cfdi:Comprobante xmlns:cfdi="http://www.sat.gob.mx/cfd/4"
    xmlns:tfd="http://www.sat.gob.mx/TimbreFiscalDigital"
    Version="{version}" Fecha="{date}" TipoDeComprobante="{kind}" Moneda="{currency}"{rate_attr}
    SubTotal="{subtotal}"{discount_attr} Total="{total}"{method_attr}>
  {related_xml}
  <cfdi:Emisor Rfc="{issuer}" Nombre="PERSONA DE PRUEBA"/>
  <cfdi:Receptor Rfc="{CLIENT_RFC}" Nombre="{receiver_name}"/>
  <cfdi:Conceptos>
    <cfdi:Concepto Importe="{subtotal}">
      <cfdi:Impuestos>
        <cfdi:Traslados><cfdi:Traslado Impuesto="002" Importe="999.99"/></cfdi:Traslados>
      </cfdi:Impuestos>
    </cfdi:Concepto>
  </cfdi:Conceptos>
  <cfdi:Impuestos TotalImpuestosTrasladados="160.00" TotalImpuestosRetenidos="119.17">
    <cfdi:Retenciones>
      <cfdi:Retencion Impuesto="001" Importe="12.50"/>
      <cfdi:Retencion Impuesto="002" Importe="106.67"/>
    </cfdi:Retenciones>
    <cfdi:Traslados><cfdi:Traslado Impuesto="002" Importe="160.00"/></cfdi:Traslados>
  </cfdi:Impuestos>
  <cfdi:Complemento>{complement}<tfd:TimbreFiscalDigital UUID="{uuid}"/></cfdi:Complemento>
</cfdi:Comprobante>
""".encode()


def docto(uuid=UUID_1, paid="1040.83", number="1", currency="MXN", equivalence="1"):
    return (
        f'<pago20:DoctoRelacionado IdDocumento="{uuid}" MonedaDR="{currency}" '
        f'EquivalenciaDR="{equivalence}" NumParcialidad="{number}" ImpPagado="{paid}"/>'
    )


def pago(*documents, date="2026-07-05T12:00:00", currency="MXN", exchange_rate="1"):
    body = "".join(documents or [docto()])
    return (
        f'<pago20:Pago FechaPago="{date}" MonedaP="{currency}" '
        f'TipoCambioP="{exchange_rate}">{body}</pago20:Pago>'
    )


def pagos(*payments, version="2.0"):
    return (
        f'<pago20:Pagos xmlns:pago20="http://www.sat.gob.mx/Pagos20" Version="{version}">'
        f'{"".join(payments)}</pago20:Pagos>'
    )


def complement(uuid, *payments, date="2026-07-06T09:00:00"):
    return cfdi(
        uuid=uuid, kind="P", currency="XXX", subtotal="0", total="0", date=date,
        complement=pagos(*payments),
    )


def credit_note(uuid, related=(UUID_1,), date="2026-07-10T10:00:00", subtotal="1000.00",
                total="1040.83", relation="01"):
    """Same taxes as the default invoice, so a full note cancels it out exactly."""
    return cfdi(
        uuid=uuid, kind="E", date=date, subtotal=subtotal, total=total,
        related=related, relation=relation,
    )
