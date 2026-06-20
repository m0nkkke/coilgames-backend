from wtforms import StringField
from wtforms.widgets import TextInput


class ReadOnlyWidget(TextInput):
    """Рендерит поле как disabled input — видно, но не редактируется"""

    def __call__(self, field, **kwargs):
        kwargs["disabled"] = True
        kwargs["style"] = "background-color: #f5f5f5; cursor: not-allowed;"
        return super().__call__(field, **kwargs)


class ReadOnlyField(StringField):
    widget = ReadOnlyWidget()

    def process_data(self, value):
        self.data = str(value) if value is not None else ""

    def process_formdata(self, valuelist):
        if valuelist and valuelist[0]:
            self.data = valuelist[0]
