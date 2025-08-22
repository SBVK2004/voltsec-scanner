import os
import yaml
import importlib.util

def load_template(template_name: str, template_type: str):
    """
    Loads and parses a scan template from the /templates folder.

    Args:
        template_name (str): Name of the template file (without extension).
        template_type (str): Either 'yml' or 'py'.

    Returns:
        dict | module | None:
            - If 'yml', returns a Python dictionary.
            - If 'py', returns a dynamically imported Python module.
            - Returns None if loading fails.
    """
    base_path = os.path.join(os.getcwd(), "templates", template_type)
    file_path = os.path.join(base_path, f"{template_name}.{template_type}")

    try:
        
        if template_type == 'yml':
            with open(file_path, 'r', encoding='utf-8') as file:
                template = yaml.safe_load(file)
            return template

        
        elif template_type == 'py':
            if not os.path.exists(file_path):
                raise FileNotFoundError(f"Template file not found: {file_path}")

            spec = importlib.util.spec_from_file_location(template_name, file_path)
            if spec is None or spec.loader is None:
                raise ImportError(f"Could not load spec for {file_path}")

            module = importlib.util.module_from_spec(spec)
            spec.loader.exec_module(module)
            return module

        else:
            raise ValueError(f"Unsupported template type: {template_type}")

    except FileNotFoundError:
        print(f"[Template Loader] Template not found: {file_path}")
        return None
    except yaml.YAMLError as e:
        print(f"[Template Loader] YAML parsing error in {file_path}: {e}")
        return None
    except Exception as e:
        print(f"[Template Loader] Error loading template {template_name}: {e}")
        return None
