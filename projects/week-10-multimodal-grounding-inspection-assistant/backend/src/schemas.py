from pydantic import BaseModel, Field, field_validator


class GroundedBox(BaseModel):
    label: str
    ymin: float = Field(ge=0, le=1000)
    xmin: float = Field(ge=0, le=1000)
    ymax: float = Field(ge=0, le=1000)
    xmax: float = Field(ge=0, le=1000)
    severity: str = "MED"

    @field_validator("ymax")
    @classmethod
    def ymax_after_ymin(cls, value: float, info):
        if "ymin" in info.data and value < info.data["ymin"]:
            raise ValueError("ymax must be greater than or equal to ymin")
        return value

    @field_validator("xmax")
    @classmethod
    def xmax_after_xmin(cls, value: float, info):
        if "xmin" in info.data and value < info.data["xmin"]:
            raise ValueError("xmax must be greater than or equal to xmin")
        return value


class StreamEvent(BaseModel):
    type: str
    text: str | None = None
    box: GroundedBox | None = None
