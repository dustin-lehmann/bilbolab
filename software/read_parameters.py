import yaml


def main():
    with open('parameters.yaml', 'r') as file:
        parameters = yaml.safe_load(file)

    print(parameters)
    return parameters

if __name__ == '__main__':
    main()