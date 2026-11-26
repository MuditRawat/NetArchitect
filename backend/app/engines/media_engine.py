from typing import Dict, List, Optional
from app.models.media import (
    EthernetStandard,
    LinkRecommendation,
    LinkRole,
    MediaRecommendationRequest,
    MediaRecommendationResponse,
    PhysicalLinkInput,
    PhysicalMedium,
    RequestedMedium,
    TransceiverRecommendation,
)


class PhysicalDistanceViolationError(Exception):
    """Raised when physical distance constraints of an explicitly requested medium are violated."""

    def __init__(self, link_id: str, distance_m: float, requested_medium: str, message: str):
        super().__init__(message)
        self.link_id = link_id
        self.distance_m = distance_m
        self.requested_medium = requested_medium
        self.message = message


class PhysicalMediaEngine:
    """Deterministic physical media recommendation engine adhering to CIC-307 specifications.

    Standard Physical Reach Boundaries:
    - Distance <= 100.0 m: Cat6a copper (10GBASE-T, IEEE 802.3an)
    - 100.0 m < Distance <= 400.0 m: OM4 multimode fiber (10GBASE-SR, IEEE 802.3ae, 850 nm)
    - 400.0 m < Distance <= 10,000.0 m: OS2 single-mode fiber (10GBASE-LR, IEEE 802.3ae, 1310 nm)
    - 10,000.0 m < Distance <= 40,000.0 m: OS2 single-mode fiber (10GBASE-ER, IEEE 802.3ae, 1550 nm)
    - Distance > 40,000.0 m: Unsupported by standard IEEE 10GBASE optics
    """

    COPPER_MAX_DISTANCE_M = 100.0
    OM4_MAX_DISTANCE_M = 400.0
    OS2_LR_MAX_DISTANCE_M = 10000.0  # 10 km
    OS2_ER_MAX_DISTANCE_M = 40000.0  # 40 km

    @classmethod
    def recommend_link(cls, link: PhysicalLinkInput) -> LinkRecommendation:
        """Evaluates an individual physical link and generates an engineering recommendation."""
        distance = link.distance_m
        req_medium = link.requested_medium
        is_explicit = req_medium != RequestedMedium.AUTO
        selection_mode = "explicit" if is_explicit else "automatic"
        warnings: List[str] = []

        # ----------------------------------------------------------------------
        # 1. Explicit Medium Constraint Validation & Distance Violation Checks
        # ----------------------------------------------------------------------
        is_copper_requested = req_medium in (RequestedMedium.CAT6A, RequestedMedium.COPPER)
        is_om4_requested = req_medium in (RequestedMedium.OM4, RequestedMedium.MULTIMODE_FIBER)
        is_os2_requested = req_medium in (RequestedMedium.OS2, RequestedMedium.SINGLE_MODE_FIBER)

        # Copper distance violation (> 100 m)
        if is_copper_requested and distance > cls.COPPER_MAX_DISTANCE_M:
            raise PhysicalDistanceViolationError(
                link_id=link.link_id,
                distance_m=distance,
                requested_medium=req_medium.value,
                message=(
                    f"Physical distance violation on link '{link.link_id}': "
                    f"Copper medium was explicitly requested ('{req_medium.value}') for a distance of {distance:.1f} m, "
                    f"which exceeds the physical 100.0-metre channel limit defined by IEEE 802.3an (10GBASE-T). "
                    f"Exceeding 100 metres causes excessive signal attenuation, insertion loss, and inter-symbol interference. "
                    f"Optical fiber (OM4 or OS2) is required."
                ),
            )

        # Multimode OM4 distance violation (> 400 m)
        if is_om4_requested and distance > cls.OM4_MAX_DISTANCE_M:
            raise PhysicalDistanceViolationError(
                link_id=link.link_id,
                distance_m=distance,
                requested_medium=req_medium.value,
                message=(
                    f"Physical distance violation on link '{link.link_id}': "
                    f"Multimode optical fiber was explicitly requested ('{req_medium.value}') for a distance of {distance:.1f} m, "
                    f"which exceeds the physical 400.0-metre modal bandwidth reach defined by IEEE 802.3ae (10GBASE-SR). "
                    f"Beyond 400 metres, modal dispersion in 50/125 μm multimode fiber induces severe pulse broadening and bit errors. "
                    f"OS2 single-mode optical fiber is required."
                ),
            )

        # ----------------------------------------------------------------------
        # 2. Unsupported Distance Above 40,000 m (40 km)
        # ----------------------------------------------------------------------
        if distance > cls.OS2_ER_MAX_DISTANCE_M:
            warnings.append(
                f"Link distance of {distance / 1000.0:.2f} km exceeds the maximum 40.0 km reach of standard "
                "IEEE 802.3ae 10GBASE-ER optics. Currently implemented standard optics do not support this distance."
            )
            rationale = (
                f"Link distance of {distance:.1f} m ({distance / 1000.0:.2f} km) exceeds the standard 40 km reach of "
                "IEEE 802.3ae 10GBASE-ER optical transceivers. Currently implemented standard optics do not support "
                "this distance. A separately engineered long-haul optical transport solution (such as carrier DWDM, "
                "OTN wavelengths, or optical amplification using Erbium-Doped Fiber Amplifiers [EDFA]) is required. "
                "Proprietary multi-source agreement (MSA) optics (such as '10GBASE-ZR' rated for 80 km) are not "
                "standardized by IEEE 802.3 and require dedicated chromatic dispersion compensation and optical "
                "link budget verification before deployment."
            )
            optical_budget_status = (
                "Unsupported reach: Link distance exceeds 40 km standard IEEE optical reach. "
                "Numerical link budget cannot be verified and standard transceivers cannot be prescribed."
            )

            return LinkRecommendation(
                link_id=link.link_id,
                source=link.source,
                destination=link.destination,
                distance_m=distance,
                link_role=link.link_role,
                recommended_medium=None,
                ethernet_standard=None,
                transceiver=None,
                technical_rationale=rationale,
                optical_budget_status=optical_budget_status,
                warnings=warnings,
                requested_medium=req_medium,
                selection_mode=selection_mode,
                is_explicit_request=is_explicit,
                request_honored=False if is_explicit else None,
                reach_supported=False,
            )

        # ----------------------------------------------------------------------
        # 3. Media & Transceiver Selection (Explicit Constraints or Automatic)
        # ----------------------------------------------------------------------
        if is_copper_requested:
            # Explicit Cat6a / Copper (Valid because distance <= 100 m)
            medium = PhysicalMedium.CAT6A
            standard = EthernetStandard.TEN_GBASE_T.value
            transceiver = TransceiverRecommendation(
                transceiver_type="10GBASE-T RJ-45",
                form_factor="RJ-45 / 10GBASE-T SFP+ or Integrated Switch Port",
                wavelength_nm=None,
                standard_reach_m=cls.COPPER_MAX_DISTANCE_M,
                connector_type="RJ-45 (8P8C)",
                notes="4-pair balanced twisted-pair Cat6a copper cabling with alien crosstalk suppression.",
            )
            rationale = (
                f"Explicit request for Cat6a copper honored: measured distance of {distance:.1f} m is within "
                f"the 100-metre maximum channel reach of IEEE 802.3an (10GBASE-T). Cat6a copper provides a cost-effective "
                f"10 Gbps interconnect supporting standard structured cabling, RJ-45 patch panels, and Power over Ethernet (PoE)."
            )
            optical_budget_status = (
                "Optical link budget not applicable: Twisted-pair copper media performance is governed by insertion loss, "
                "NEXT (near-end crosstalk), and alien crosstalk channel standards rather than optical attenuation."
            )

            if distance >= 90.0:
                warnings.append(
                    f"Link distance of {distance:.1f} m is approaching the 100.0 m horizontal channel limit. "
                    "Ensure total patch cord length does not exceed 10 m (90 m permanent link + 10 m cords per ANSI/TIA-568)."
                )

        elif is_om4_requested:
            # Explicit OM4 / Multimode Fiber (Valid because distance <= 400 m)
            medium = PhysicalMedium.OM4
            standard = EthernetStandard.TEN_GBASE_SR.value
            transceiver = TransceiverRecommendation(
                transceiver_type="10GBASE-SR SFP+",
                form_factor="SFP+",
                wavelength_nm=850,
                standard_reach_m=cls.OM4_MAX_DISTANCE_M,
                connector_type="LC Duplex",
                notes="850 nm VCSEL optics over 50/125 μm laser-optimized multimode fiber (4700 MHz·km modal bandwidth).",
            )
            rationale = (
                f"Explicit request for OM4 multimode fiber honored: measured distance of {distance:.1f} m is within "
                f"the 400-metre reach of OM4 laser-optimized multimode fiber under IEEE 802.3ae (10GBASE-SR). "
                f"OM4 utilizing 850 nm VCSEL optics provides high-bandwidth, low-loss interconnects with significantly "
                f"lower transceiver costs than single-mode alternatives."
            )
            optical_budget_status = (
                f"Qualitative Reach Justification: Distance of {distance:.1f} m is within the 400 m rated reach of OM4 / 10GBASE-SR. "
                f"A verified numerical link-budget calculation cannot yet be computed because specific optical parameters "
                f"(transmitter launch power, receiver sensitivity, fiber attenuation of ~3.0 dB/km @ 850 nm, connector loss, and splice loss) "
                f"were not supplied in the input."
            )

            if distance <= cls.COPPER_MAX_DISTANCE_M:
                warnings.append(
                    f"OM4 multimode fiber was explicitly requested for a distance of {distance:.1f} m. "
                    "While physically valid and immune to electromagnetic interference, Cat6a copper is typically "
                    "more cost-effective for horizontal runs under 100 m."
                )
            elif distance >= 380.0:
                warnings.append(
                    f"Link distance of {distance:.1f} m is close to the 400.0 m OM4 modal bandwidth boundary. "
                    "Consider OS2 single-mode fiber if future bandwidth upgrades (e.g. 40G/100G) or path rerouting are anticipated."
                )

        elif is_os2_requested:
            # Explicit OS2 / Single-Mode Fiber (Valid up to 40 km)
            medium = PhysicalMedium.OS2

            if distance <= cls.OS2_LR_MAX_DISTANCE_M:
                standard = EthernetStandard.TEN_GBASE_LR.value
                transceiver = TransceiverRecommendation(
                    transceiver_type="10GBASE-LR SFP+",
                    form_factor="SFP+",
                    wavelength_nm=1310,
                    standard_reach_m=cls.OS2_LR_MAX_DISTANCE_M,
                    connector_type="LC Duplex",
                    notes="1310 nm DFB laser over 9/125 μm low-water-peak OS2 single-mode fiber with reach up to 10 km.",
                )
                rationale = (
                    f"Explicit request for OS2 single-mode fiber honored: measured distance of {distance:.1f} m "
                    f"is within the 10 km reach of IEEE 802.3ae 10GBASE-LR (1310 nm) optics. OS2 single-mode fiber "
                    f"eliminates intermodal dispersion, providing future-proof high-bandwidth transit with low attenuation (~0.4 dB/km)."
                )
                optical_budget_status = (
                    f"Qualitative Reach Justification: Distance of {distance:.1f} m is within the 10,000 m (10 km) rated reach of 10GBASE-LR OS2 optics. "
                    f"A verified numerical link-budget calculation cannot yet be computed because specific optical launch power, "
                    f"receiver sensitivity, and connector/splice loss parameters were not supplied in the input."
                )
            else:
                standard = EthernetStandard.TEN_GBASE_ER.value
                transceiver = TransceiverRecommendation(
                    transceiver_type="10GBASE-ER SFP+",
                    form_factor="SFP+",
                    wavelength_nm=1550,
                    standard_reach_m=cls.OS2_ER_MAX_DISTANCE_M,
                    connector_type="LC Duplex",
                    notes="1550 nm cooled EML laser over OS2 single-mode fiber designed for extended reach up to 40 km.",
                )
                rationale = (
                    f"Explicit request for OS2 single-mode fiber honored: measured distance of {distance:.1f} m "
                    f"({distance / 1000.0:.2f} km) requires 10GBASE-ER optics (1550 nm) to achieve reach up to 40 km, "
                    f"leveraging the minimum attenuation window of OS2 fiber (~0.25 dB/km)."
                )
                optical_budget_status = (
                    f"Qualitative Reach Justification: Distance of {distance:.1f} m ({distance / 1000.0:.2f} km) is within the 40 km rated reach of 10GBASE-ER OS2 optics. "
                    f"A verified numerical link-budget calculation cannot yet be computed because optical launch power, "
                    f"receiver sensitivity, and connector/splice attenuation parameters were not supplied in the input."
                )

            if distance <= cls.COPPER_MAX_DISTANCE_M:
                warnings.append(
                    f"OS2 single-mode fiber was explicitly requested for a short distance of {distance:.1f} m. "
                    "While physically valid and immune to EMI, Cat6a copper or OM4 multimode fiber are significantly "
                    "more cost-effective for runs under 100 m."
                )
            elif distance <= cls.OM4_MAX_DISTANCE_M:
                warnings.append(
                    f"OS2 single-mode fiber was explicitly requested for a distance of {distance:.1f} m. "
                    "While eliminating modal dispersion, OM4 multimode fiber with lower-cost 850 nm VCSEL optics is "
                    "typically standard for campus distribution under 400 m."
                )

        else:
            # ------------------------------------------------------------------
            # Automatic Selection Mode (Pure Distance Ladder)
            # ------------------------------------------------------------------
            if distance <= cls.COPPER_MAX_DISTANCE_M:
                medium = PhysicalMedium.CAT6A
                standard = EthernetStandard.TEN_GBASE_T.value
                transceiver = TransceiverRecommendation(
                    transceiver_type="10GBASE-T RJ-45",
                    form_factor="RJ-45 / 10GBASE-T SFP+ or Integrated Switch Port",
                    wavelength_nm=None,
                    standard_reach_m=cls.COPPER_MAX_DISTANCE_M,
                    connector_type="RJ-45 (8P8C)",
                    notes="4-pair balanced twisted-pair Cat6a copper cabling with alien crosstalk suppression.",
                )
                rationale = (
                    f"Measured distance of {distance:.1f} m is within the 100-metre maximum channel limit "
                    f"of IEEE 802.3an (10GBASE-T). Cat6a copper provides a cost-effective 10 Gbps interconnect "
                    f"supporting standard structured cabling, RJ-45 patch panels, and Power over Ethernet (PoE) delivery."
                )
                optical_budget_status = (
                    "Optical link budget not applicable: Twisted-pair copper media performance is governed by insertion loss, "
                    "NEXT (near-end crosstalk), and alien crosstalk channel standards rather than optical attenuation."
                )

                if distance >= 90.0:
                    warnings.append(
                        f"Link distance of {distance:.1f} m is approaching the 100.0 m horizontal channel limit. "
                        "Ensure total patch cord length does not exceed 10 m (90 m permanent link + 10 m cords per ANSI/TIA-568)."
                    )
                if link.link_role in (LinkRole.CORE, LinkRole.BACKBONE, LinkRole.WAN):
                    warnings.append(
                        f"Link role is '{link.link_role.value}', but copper Cat6a is recommended based solely on distance ({distance:.1f} m). "
                        "For campus inter-building core backbones, optical fiber is strongly recommended to eliminate ground loops and electromagnetic interference."
                    )

            elif distance <= cls.OM4_MAX_DISTANCE_M:
                medium = PhysicalMedium.OM4
                standard = EthernetStandard.TEN_GBASE_SR.value
                transceiver = TransceiverRecommendation(
                    transceiver_type="10GBASE-SR SFP+",
                    form_factor="SFP+",
                    wavelength_nm=850,
                    standard_reach_m=cls.OM4_MAX_DISTANCE_M,
                    connector_type="LC Duplex",
                    notes="850 nm VCSEL optics over 50/125 μm laser-optimized multimode fiber (4700 MHz·km modal bandwidth).",
                )
                rationale = (
                    f"Measured distance of {distance:.1f} m exceeds the 100-metre copper physical limit, but falls strictly "
                    f"within the 400-metre reach of OM4 laser-optimized multimode fiber under IEEE 802.3ae (10GBASE-SR). "
                    f"OM4 utilizing 850 nm VCSEL optics provides high-bandwidth, low-loss interconnects with significantly "
                    f"lower transceiver costs than single-mode alternatives."
                )
                optical_budget_status = (
                    f"Qualitative Reach Justification: Distance of {distance:.1f} m is within the 400 m rated reach of OM4 / 10GBASE-SR. "
                    f"A verified numerical link-budget calculation cannot yet be computed because specific optical parameters "
                    f"(transmitter launch power, receiver sensitivity, fiber attenuation of ~3.0 dB/km @ 850 nm, connector loss, and splice loss) "
                    f"were not supplied in the input."
                )

                if distance >= 380.0:
                    warnings.append(
                        f"Link distance of {distance:.1f} m is close to the 400.0 m OM4 modal bandwidth boundary. "
                        "Consider OS2 single-mode fiber if future bandwidth upgrades (e.g. 40G/100G) or path rerouting are anticipated."
                    )

            elif distance <= cls.OS2_LR_MAX_DISTANCE_M:
                medium = PhysicalMedium.OS2
                standard = EthernetStandard.TEN_GBASE_LR.value
                transceiver = TransceiverRecommendation(
                    transceiver_type="10GBASE-LR SFP+",
                    form_factor="SFP+",
                    wavelength_nm=1310,
                    standard_reach_m=cls.OS2_LR_MAX_DISTANCE_M,
                    connector_type="LC Duplex",
                    notes="1310 nm DFB laser over 9/125 μm low-water-peak OS2 single-mode fiber with reach up to 10 km.",
                )
                rationale = (
                    f"Measured distance of {distance:.1f} m exceeds the 400-metre modal dispersion limit of multimode fiber. "
                    f"OS2 single-mode fiber is required to prevent intermodal distortion. Paired with 10GBASE-LR (1310 nm) optics, "
                    f"it provides reliable transmission up to 10 km with low chromatic dispersion and ~0.4 dB/km attenuation."
                )
                optical_budget_status = (
                    f"Qualitative Reach Justification: Distance of {distance:.1f} m is within the 10,000 m (10 km) rated reach of 10GBASE-LR OS2 optics. "
                    f"A verified numerical link-budget calculation cannot yet be computed because specific optical launch power, "
                    f"receiver sensitivity, and connector/splice loss parameters were not supplied in the input."
                )

            else:
                medium = PhysicalMedium.OS2
                standard = EthernetStandard.TEN_GBASE_ER.value
                transceiver = TransceiverRecommendation(
                    transceiver_type="10GBASE-ER SFP+",
                    form_factor="SFP+",
                    wavelength_nm=1550,
                    standard_reach_m=cls.OS2_ER_MAX_DISTANCE_M,
                    connector_type="LC Duplex",
                    notes="1550 nm cooled EML laser over OS2 single-mode fiber designed for extended reach up to 40 km.",
                )
                rationale = (
                    f"Measured distance of {distance:.1f} m ({distance / 1000.0:.2f} km) exceeds the standard 10 km reach of 10GBASE-LR optics. "
                    f"10GBASE-ER operating at 1550 nm is required to leverage the lower attenuation window of OS2 fiber (~0.25 dB/km) "
                    f"and higher laser output power, supporting extended metropolitan transit up to 40 km."
                )
                optical_budget_status = (
                    f"Qualitative Reach Justification: Distance of {distance:.1f} m ({distance / 1000.0:.2f} km) is within the 40 km rated reach of 10GBASE-ER OS2 optics. "
                    f"A verified numerical link-budget calculation cannot yet be computed because optical launch power, "
                    f"receiver sensitivity, and connector/splice attenuation parameters were not supplied in the input."
                )

        return LinkRecommendation(
            link_id=link.link_id,
            source=link.source,
            destination=link.destination,
            distance_m=distance,
            link_role=link.link_role,
            recommended_medium=medium,
            ethernet_standard=standard,
            transceiver=transceiver,
            technical_rationale=rationale,
            optical_budget_status=optical_budget_status,
            warnings=warnings,
            requested_medium=req_medium,
            selection_mode=selection_mode,
            is_explicit_request=is_explicit,
            request_honored=True if is_explicit else None,
            reach_supported=True,
        )

    @classmethod
    def recommend_all(cls, request: MediaRecommendationRequest) -> MediaRecommendationResponse:
        """Processes a collection of links and produces structured recommendations."""
        recommendations = [cls.recommend_link(link) for link in request.links]

        # Generate summary counts
        summary: Dict[str, int] = {}
        for rec in recommendations:
            key = rec.recommended_medium.value if rec.recommended_medium else "Unsupported (exceeds 40 km)"
            summary[key] = summary.get(key, 0) + 1

        return MediaRecommendationResponse(
            total_links=len(recommendations),
            media_summary=summary,
            recommendations=recommendations,
        )
