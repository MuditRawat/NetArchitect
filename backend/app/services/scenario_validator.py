from typing import Any, Dict, List, Optional
from app.engines.scenario_catalog import ScenarioCatalog
from app.models.scenario import (
    NetworkInputRequest,
    ResiliencyLevel,
    ScenarioType,
    ValidationResponse,
    ValidationStatus,
)


class ScenarioValidator:
    """Service responsible for validating network scenarios and input parameter sets."""

    @classmethod
    def validate(cls, request: NetworkInputRequest) -> ValidationResponse:
        errors: List[str] = []
        warnings: List[str] = []
        messages: List[str] = []
        field_errors: Dict[str, List[str]] = {}

        def add_error(field: str, message: str) -> None:
            errors.append(message)
            field_errors.setdefault(field, []).append(message)

        def add_warning(message: str) -> None:
            warnings.append(message)

        # 1. Base Parameter Sanity Checks
        if request.sites_count <= 0:
            add_error("sites_count", f"Sites count must be a positive integer (> 0); received {request.sites_count}")

        if request.endpoints_count < 0:
            add_error("endpoints_count", f"Endpoints count cannot be negative; received {request.endpoints_count}")

        if request.users_count is not None and request.users_count < 0:
            add_error("users_count", f"Users count cannot be negative; received {request.users_count}")

        if request.max_link_distance_m is not None and request.max_link_distance_m < 0:
            add_error("max_link_distance_m", f"Physical link distance cannot be negative; received {request.max_link_distance_m}")

        if request.required_bandwidth_mbps is not None and request.required_bandwidth_mbps <= 0:
            add_error("required_bandwidth_mbps", f"Required bandwidth must be greater than 0 Mbps; received {request.required_bandwidth_mbps}")

        # 2. Scenario-Specific Constraints & Preset Conformance
        if request.scenario_type == ScenarioType.CAMPUS_LAN:
            preset = ScenarioCatalog.get_by_id("campus_lan")
            if request.sites_count != 3:
                add_error(
                    "sites_count",
                    f"Campus LAN specification requires exactly 3 buildings; received {request.sites_count}",
                )
            if request.endpoints_count != 1600:
                add_error(
                    "endpoints_count",
                    f"Campus LAN specification requires exactly 1,600 endpoints; received {request.endpoints_count}",
                )
            if request.max_link_distance_m is not None and request.max_link_distance_m > 400.0:
                add_warning(
                    f"Campus LAN specification defines campus scale below 400 metres. "
                    f"Specified maximum link distance of {request.max_link_distance_m:.1f}m exceeds typical campus perimeter."
                )
            messages.append("Validated against official CIC-307 Campus LAN reference specification.")

        elif request.scenario_type == ScenarioType.METRO_MAN:
            preset = ScenarioCatalog.get_by_id("metro_man")
            if request.sites_count != 3:
                add_error(
                    "sites_count",
                    f"Metro MAN specification requires exactly 3 sites (Headquarters plus 2 remote sites); received {request.sites_count}",
                )
            # Metro MAN specifies 450 users
            if request.users_count is not None and request.users_count != 450:
                add_error(
                    "users_count",
                    f"Metro MAN specification requires exactly 450 users; received {request.users_count}",
                )
            elif request.users_count is None and request.endpoints_count != 450:
                add_error(
                    "endpoints_count",
                    f"Metro MAN specification specifies 450 user endpoints; received {request.endpoints_count}",
                )

            if request.max_link_distance_m is not None:
                if request.max_link_distance_m < 15000.0 or request.max_link_distance_m > 35000.0:
                    add_warning(
                        f"Metro MAN specification defines remote connectivity range of 15–35 km. "
                        f"Specified distance of {request.max_link_distance_m / 1000.0:.1f} km falls outside standard range."
                    )
            messages.append("Validated against official CIC-307 Metro MAN reference specification.")

        elif request.scenario_type == ScenarioType.GLOBAL_WAN:
            preset = ScenarioCatalog.get_by_id("global_wan")
            if request.sites_count != 5:
                add_error(
                    "sites_count",
                    f"Global WAN specification requires exactly 5 sites (4 cities plus 1 cloud VPC); received {request.sites_count}",
                )
            if request.endpoints_count != 2000:
                add_error(
                    "endpoints_count",
                    f"Global WAN specification requires exactly 2,000 IoT/scanner endpoints; received {request.endpoints_count}",
                )
            messages.append("Validated against official CIC-307 Global WAN reference specification.")

        elif request.scenario_type == ScenarioType.CUSTOM:
            # Custom scenarios accept valid user values without forcing preset constraints
            messages.append("Validated custom architectural parameters.")

            # Contextual advisory warnings for custom designs
            if request.sites_count == 1 and request.endpoints_count > 5000:
                add_warning(
                    f"High single-site device volume ({request.endpoints_count} endpoints). "
                    "Recommend redundant distribution and core layer switching."
                )

            if request.max_link_distance_m is not None and request.max_link_distance_m > 100.0:
                if request.scenario_type == ScenarioType.CUSTOM and request.max_link_distance_m < 2000.0:
                    add_warning(
                        f"Maximum link distance of {request.max_link_distance_m:.1f}m exceeds 100m UTP standard. "
                        "Multimode or single-mode optical fiber runs will be necessary."
                    )

            if request.resiliency_level == ResiliencyLevel.MISSION_CRITICAL:
                if not request.redundancy_requirements:
                    add_warning(
                        "Mission-critical resiliency level requested, but no specific redundancy requirements specified."
                    )

        # 3. Parameter Census (Specified vs Unspecified)
        all_possible_params = [
            "scenario_type",
            "network_name",
            "sites_count",
            "endpoints_count",
            "users_count",
            "max_link_distance_m",
            "endpoint_density",
            "required_bandwidth_mbps",
            "resiliency_level",
            "redundancy_requirements",
            "descriptive_requirements",
        ]

        specified_parameters: List[str] = []
        unspecified_parameters: List[str] = []

        req_dict = request.model_dump()
        for param in all_possible_params:
            val = req_dict.get(param)
            if val is not None and val != "" and val != []:
                specified_parameters.append(param)
            else:
                unspecified_parameters.append(param)

        # 4. Determine Validation Status
        is_valid = len(errors) == 0
        if not is_valid:
            status = ValidationStatus.INVALID
        elif len(warnings) > 0:
            status = ValidationStatus.VALID_WITH_WARNINGS
        else:
            status = ValidationStatus.VALID

        # Normalized parameters payload
        normalized = req_dict.copy()

        return ValidationResponse(
            is_valid=is_valid,
            validation_status=status,
            scenario_type=request.scenario_type,
            scenario_name=request.network_name,
            normalized_parameters=normalized,
            specified_parameters=specified_parameters,
            unspecified_parameters=unspecified_parameters,
            errors=errors,
            warnings=warnings,
            messages=messages,
            field_errors=field_errors,
        )
