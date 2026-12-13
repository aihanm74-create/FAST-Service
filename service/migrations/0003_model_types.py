from django.db import migrations, models

class Migration(migrations.Migration):
    dependencies = [("service", "0002_model_types")]
    operations = [migrations.AlterField(model_name="assetcategory", name="model_3d_type", field=models.CharField("3D модель түрі", max_length=24, default="cnc", choices=[('cnc', '3D: CNC Станок'), ('compressor', '3D: Компрессор'), ('generator', '3D: Дизель-генератор'), ('robot', '3D: Өнеркәсіптік манипулятор'), ('pump', '3D: Сорғы'), ('motor', '3D: Электрқозғалтқыш'), ('conveyor', '3D: Конвейер'), ('fan', '3D: Желдеткіш'), ('lathe', 'Токарь станогы'), ('press', 'Гидравликалық пресс'), ('transformer', 'Трансформатор'), ('cooler', 'Салқындатқыш')]))]
